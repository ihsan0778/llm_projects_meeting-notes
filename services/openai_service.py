"""
OpenAI service for extracting meeting notes and action items.
"""

from typing import Dict

from openai import OpenAI

from config import settings
from services.llm_providers import analyze_with_ollama, analyze_with_openai


class OpenAIService:
    """Handles OpenAI API interactions for meeting analysis."""

    def __init__(self):
        """Initialize OpenAI client."""
        if not settings.openai_api_key:
            raise ValueError("OpenAI API key is required")

        self.client = OpenAI(api_key=settings.openai_api_key)

    async def extract_meeting_notes(self, transcription: str) -> Dict[str, any]:
        """
        Extract meeting notes, action items, and summary from transcription.
        Uses a robust rule-based heuristic to avoid dumping the whole transcript
        into action items and to generate concise, presentation-ready output.
        """
        text = (transcription or "").strip()
        if len(text) < 10:
            return {"meeting_notes": "", "action_items": [], "summary": ""}

        # 1) Provider (ollama/openai) 2) Fallback to rules
        provider = "openai"  # Force high-context model for cleaner output

        try:
            analyzed = None
            if provider == "ollama":
                analyzed = await self._call_provider_async("ollama", text)
            elif provider == "openai":
                analyzed = await self._call_provider_async("openai", text)
            if analyzed:
                # Normalize meeting_notes to bullets string for existing UI
                notes_value = analyzed.get("meeting_notes", [])
                if isinstance(notes_value, list):
                    analyzed["meeting_notes"] = "\n".join(
                        [f"- {n.strip()}" for n in notes_value if str(n).strip()]
                    )
                elif isinstance(notes_value, str):
                    analyzed["meeting_notes"] = notes_value.strip()
                else:
                    analyzed["meeting_notes"] = ""
                # Normalize action item phrasing to imperative/impersonal
                actions_value = analyzed.get("action_items") or []

                def _normalize_task(t: str) -> str:
                    import re

                    s = (t or "").strip()
                    s = re.sub(
                        r"^(so\s+|yeah,\s+|well,\s+|you know,\s+|i mean,\s+)",
                        "",
                        s,
                        flags=re.I,
                    )
                    s = re.sub(
                        r"^(we|i|you|let's|lets)\s+(will|should|need to|are going to|plan to)\s+",
                        "",
                        s,
                        flags=re.I,
                    )
                    s = re.sub(
                        r"\b(we\s+will|we\s+should|we\s+need to|we\s+are going to)\b\s*",
                        "",
                        s,
                        flags=re.I,
                    )
                    s = re.sub(r"\byou know\b", "", s, flags=re.I)
                    s = s.strip().rstrip(" .!;")
                    return s

                normalized_actions = []
                for a in actions_value:
                    if isinstance(a, dict):
                        task = _normalize_task(a.get("task", ""))
                        lower = task.lower()
                        # Exclude non-actions/policies/fillers
                        exclude_chunks = [
                            "it's worth",
                            "should be thinking",
                            "friendly reminder",
                            "won't move automatically",
                            "say hi",
                            "hi chuck",
                            "thanks",
                            "welcome",
                            "social value",
                            "good point",
                            "recently",
                            "right now",
                            "are all under",
                            "consider",
                            "there's a link",
                            "other weeks",
                            "have been",
                        ]
                        if any(x in lower for x in exclude_chunks):
                            continue
                        # Enforce short imperative length
                        words = [w for w in task.split() if w]
                        if len(words) > 14:
                            task = " ".join(words[:14]) + "..."
                        if task:
                            normalized_actions.append(
                                {
                                    "task": task,
                                    "assignee": a.get("assignee") or "TBD",
                                    "deadline": a.get("deadline") or "TBD",
                                }
                            )
                    elif isinstance(a, str):
                        task = _normalize_task(a)
                        lower = task.lower()
                        exclude_chunks = [
                            "it's worth",
                            "should be thinking",
                            "friendly reminder",
                            "won't move automatically",
                            "say hi",
                            "hi chuck",
                            "thanks",
                            "welcome",
                            "good point",
                        ]
                        if any(x in lower for x in exclude_chunks):
                            continue
                        words = [w for w in task.split() if w]
                        if len(words) > 14:
                            task = " ".join(words[:14]) + "..."
                        if task:
                            normalized_actions.append(
                                {"task": task, "assignee": "TBD", "deadline": "TBD"}
                            )
                analyzed["action_items"] = normalized_actions[:10]
                analyzed["summary"] = (analyzed.get("summary") or "").strip()
                analyzed["action_items"] = analyzed.get("action_items") or []
                return analyzed
        except Exception:
            # Ignore and fallback to rules
            pass

        return self._rule_based_analysis_v2(text)

    def _rule_based_analysis_v2(self, transcription: str) -> Dict[str, any]:
        """
        More robust extractor:
        - Splits into sentences
        - Classifies sentences into actions vs notes using keyword patterns and length limits
        - Generates concise, 1-3 sentence summary from most informative sentences
        """
        import re

        text = (transcription or "").strip()
        if len(text) < 10:
            return {"meeting_notes": "", "action_items": [], "summary": ""}

        # 1) Sentence segmentation (tolerant of missing newlines)
        # Normalize whitespace
        compact = re.sub(r"\s+", " ", text)
        # Split on ., !, ? while keeping abbreviations simple
        raw_sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", compact)
        # Fallback if nothing split
        if len(raw_sentences) == 1:
            # Try commas/semicolons as soft boundaries
            raw_sentences = re.split(r"(?<=[,;])\s+", compact)

        # Clean sentences
        sentences = [
            s.strip().strip("-•*") for s in raw_sentences if len(s.strip()) >= 5
        ]

        # 2) Scoring helpers
        action_kw = [
            "action",
            "todo",
            "task",
            "assign",
            "follow up",
            "follow-up",
            "next step",
            "need to",
            "should",
            "must",
            "will",
            "going to",
            "plan to",
            "please",
            "send",
            "share",
            "review",
            "prepare",
            "schedule",
            "set up",
            "create",
            "update",
            "fix",
            "deploy",
            "test",
            "document",
            "confirm",
            "finalize",
            "align",
            "summarize",
            "collect",
            "gather",
            "present",
            "write",
        ]
        # Phrases that are commonly non-action, policy, or filler — exclude from actions
        exclude_kw = [
            "anyone that can't make a meeting",
            "it will just happen",
            "won't move automatically",
            "friendly reminder",
            "you know",
            "i mean",
            "just ",
            " as we see gaps",
            "as we're seeing gaps",
            "we've been",
            "we have been",
            "general policy",
            "add mine as well",
        ]
        note_kw = [
            "decision",
            "decided",
            "agreed",
            "concluded",
            "discussion",
            "key",
            "important",
            "risk",
            "issue",
            "blocked",
            "update",
            "progress",
            "because",
            "note",
        ]

        def contains_any(text_lc: str, terms: list[str]) -> bool:
            return any(t in text_lc for t in terms)

        # 3) Classify sentences
        actions: list[dict] = []
        notes: list[str] = []
        informative: list[tuple[int, str]] = []  # (score, sentence)

        for s in sentences:
            s_lc = s.lower()
            word_count = max(1, len(s.split()))

            # Compute informativeness score (for summary)
            score = 0
            if contains_any(s_lc, note_kw):
                score += 2
            if contains_any(s_lc, action_kw):
                score += 2
            if 8 <= word_count <= 28:
                score += 1
            informative.append((score, s))

            # Identify action sentences using keywords and reasonable length
            # --- improved action detection ---
            starts_with_imperative = bool(
                re.match(
                    r"^(please|schedule|send|review|prepare|create|update|finalize|confirm|set up|assign|follow up|document|test|deploy|collect|gather|align|write|present|demo|walkthrough)\b",
                    s_lc,
                )
            )

            # capture natural commitments: "John can", "I will", "I'll", "I'll follow up", "John offered to", "John will demo"
            has_commitment_phrase = bool(
                re.search(
                    r"\b(we\s+(need to|should|will|must|plan to)|i\s+(will|ll|am going to)|let's|john\s+can|john\s+will|john\s+offer|offer(ed)?\s+to|can\s+you|could\s+you)\b",
                    s_lc,
                    flags=re.I,
                )
            )

            # capture sentences containing clear action verbs anywhere
            contains_action_word = contains_any(s_lc, action_kw)

            # exclude purely social/filler lines
            is_excluded = contains_any(s_lc, exclude_kw) or s_lc.startswith(
                ("hi ", "hello ", "thanks", "goodbye", "welcome")
            )

            looks_action = (
                starts_with_imperative or has_commitment_phrase or contains_action_word
            ) and not is_excluded
            # --- end improved detection ---

            if (
                looks_action
                and not is_excluded
                and 4 <= word_count <= 28
                and not s_lc.startswith(("hi", "welcome", "thanks", "good call"))
            ):
                # Skip vague or non-action sentences
                if re.search(
                    r"\b(can|may|might|could|going to start|it's worth|maybe|i think|seems|looks like)\b",
                    s_lc,
                ):
                    continue

                # Clean up filler and pronouns
                task = re.sub(
                    r"^(so|well|yeah|you know|i mean|please|and)\s+", "", s, flags=re.I
                )
                task = re.sub(
                    r"^(we|i|you|they|let's|lets)\s+(will|should|need to|are going to|plan to|'re going to|'ll)\s+",
                    "",
                    task,
                    flags=re.I,
                )
                task = re.sub(r"\b(i|we|you|they|'re|'s)\b", "", task, flags=re.I)
                task = re.sub(r"\b(can|could|might|may|maybe)\b", "", task, flags=re.I)
                task = re.sub(
                    r"\b(because|so that|in order to|which|that)\b.*",
                    "",
                    task,
                    flags=re.I,
                )
                task = re.sub(r"\s+", " ", task).strip().rstrip(" .!;")

                # Truncate long tasks
                words = task.split()
                if len(words) > 14:
                    task = " ".join(words[:14]) + "..."
                task = re.sub(r"\byou know\b", "", task, flags=re.I).strip()

                # skip non-imperative or vague tasks
                if re.search(
                    r"\b(was|were|had|has|have|did|done|been|being|are|is|am|'re|'s)\b",
                    task.lower(),
                ):
                    continue
                if len(task.split()) < 3 or len(task.split()) > 14:
                    continue
                if not re.search(
                    r"\b(review|update|finalize|prepare|send|create|schedule|reach out|follow up|confirm|discuss|check|provide|share|submit|assign|support|monitor|plan)\b",
                    task.lower(),
                ):
                    continue
                if 4 <= len(task) <= 120 and not contains_any(
                    task.lower(),
                    [
                        "add mine as well",
                        "won't move automatically",
                        "friendly reminder",
                        "anyone that can't make a meeting",
                        "just",
                    ],
                ):
                    actions.append({"task": task, "assignee": "TBD", "deadline": "TBD"})

                continue

            # Otherwise, treat as potential note if it seems informative
            if contains_any(s_lc, note_kw) or 10 <= word_count <= 40:
                notes.append(s)

        # 4) Deduplicate and tidy results
        def unique_by(seq, key=lambda x: x):
            seen = set()
            out = []
            for item in seq:
                k = key(item)
                if k not in seen:
                    seen.add(k)
                    out.append(item)
            return out

        notes = unique_by(notes, key=lambda x: x.lower())[:10]
        actions = unique_by(actions, key=lambda x: x["task"].lower())[:10]

        # 5) Build meeting notes as bullets (string, as expected by UI)
        meeting_notes = "\n".join([f"- {n}" for n in notes]) if notes else ""

        # 6) Build concise summary from top informative sentences
        informative.sort(key=lambda t: t[0], reverse=True)
        top_sents = [s for sc, s in informative if sc > 0][:3]
        # Filter summary to include only decision/action-related lines
        summary = " ".join(
            [
                s
                for s in top_sents
                if re.search(
                    r"(decided|agreed|finalize|review|plan|kick off|meeting)",
                    s,
                    flags=re.I,
                )
            ]
        )[:400]
        if not summary:
            summary = " ".join([s for s in sentences if "meeting" in s.lower()][:2])[
                :400
            ]

        print(
            f"Rule-based analysis: {len(notes)} notes, {len(actions)} actions, summary_len={len(summary)}"
        )
        return {
            "meeting_notes": meeting_notes,
            "action_items": actions,
            "summary": summary,
        }

    async def _call_provider_async(
        self, which: str, transcription: str
    ) -> Dict[str, any]:
        import asyncio

        prompt = self._create_analysis_prompt(transcription)

        def run_call():
            if which == "ollama":
                return analyze_with_ollama(prompt)
            elif which == "openai":
                return analyze_with_openai(prompt)
            else:
                raise ValueError("Unknown provider")

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, run_call)

    def _create_analysis_prompt(self, transcription: str) -> str:
        return f"""
    You are an expert meeting summarizer.

    Analyze the following meeting transcript and extract these three sections clearly:

    1. **Meeting Notes (Session-wise)** — group key discussions under logical sections 
    (like Introductions, Project Updates, Decisions, Action Planning, etc.). 
    Each section should contain 2–3 concise, natural sentences.

    2. **Action Items** — list only actionable tasks with clear verbs 
    (e.g., “Review”, “Finalize”, “Prepare”, “Reach out”, “Share feedback”, “Attend”). 
    Ignore filler or descriptive statements.

    3. **Summary** — write a short paragraph summarizing the overall meeting purpose and outcomes.

    Respond ONLY in this structured JSON format:
    {{
    "meeting_notes": "string (multi-paragraph)",
    "action_items": [
        {{"task": "string", "assignee": "string", "deadline": "string"}}
    ],
    "summary": "string"
    }}

    Transcription:
    {transcription}
    """

    def _parse_text_response(self, content: str) -> Dict[str, any]:
        """Parse text response when JSON parsing fails."""
        lines = content.split("\n")
        meeting_notes = []
        action_items = []
        summary = ""

        current_section = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if "meeting notes" in line.lower() or "key points" in line.lower():
                current_section = "notes"
            elif "action items" in line.lower() or "tasks" in line.lower():
                current_section = "actions"
            elif "summary" in line.lower():
                current_section = "summary"
            elif line.startswith("-") or line.startswith("*"):
                if current_section == "notes":
                    meeting_notes.append(line[1:].strip())
                elif current_section == "actions":
                    action_items.append(
                        {"task": line[1:].strip(), "assignee": "TBD", "deadline": "TBD"}
                    )
            elif current_section == "summary":
                summary += line + " "
            elif current_section == "notes" and not line.startswith("#"):
                meeting_notes.append(line)

        return {
            "meeting_notes": "\n".join(meeting_notes)
            if meeting_notes
            else "No meeting notes extracted",
            "action_items": action_items if action_items else [],
            "summary": summary.strip() if summary else "No summary available",
        }

    def test_connection(self) -> bool:
        """Test OpenAI API connection."""
        try:
            response = self.client.chat.completions.create(
                model="gpt-4-turbo",
                messages=[{"role": "user", "content": "Test"}],
                max_tokens=5,
            )
            return True
        except Exception:
            return False
