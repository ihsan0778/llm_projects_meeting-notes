document.getElementById('uploadForm').addEventListener('submit', async function(e) {
    e.preventDefault();
    
    const fileInput = document.getElementById('audioFile');
    const submitBtn = document.getElementById('submitBtn');
    const btnText = document.getElementById('btnText');
    const spinner = document.getElementById('spinner');
    const results = document.getElementById('results');
    const error = document.getElementById('error');
    
    if (!fileInput.files[0]) {
        showError('Please select a file');
        return;
    }
    
    // Show loading state
    submitBtn.disabled = true;
    btnText.textContent = 'Processing...';
    spinner.classList.remove('d-none');
    results.classList.add('d-none');
    error.classList.add('d-none');
    
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    
    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (data.success) {
            displayResults(data);
        } else {
            showError(data.detail || 'Processing failed');
        }
    } catch (err) {
        showError('Network error: ' + err.message);
    } finally {
        // Reset button state
        submitBtn.disabled = false;
        btnText.textContent = 'Extract Notes & Action Items';
        spinner.classList.add('d-none');
    }
});

function displayResults(data) {
    document.getElementById('meetingNotes').innerHTML = 
        data.meeting_notes.replace(/\n/g, '<br>');
    
    const actionItemsHtml = data.action_items.map(item => 
        `<div class="mb-2">
            <strong>Task:</strong> ${item.task}<br>
            <small class="text-muted">Assignee: ${item.assignee} | Deadline: ${item.deadline}</small>
        </div>`
    ).join('');
    
    document.getElementById('actionItems').innerHTML = 
        actionItemsHtml || '<p class="text-muted">No action items found</p>';
    
    document.getElementById('summary').innerHTML = 
        data.summary.replace(/\n/g, '<br>');
    
    document.getElementById('results').classList.remove('d-none');
}

function showError(message) {
    const error = document.getElementById('error');
    error.textContent = message;
    error.classList.remove('d-none');
}

