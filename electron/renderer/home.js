let selectedFolder = null;
let selectedPath = '';

async function checkOllama() {
  try {
    const res = await fetch('http://localhost:11434/api/tags');
    if (res.ok) {
      document.getElementById('ollama-warning').style.display = 'none';
      if (selectedPath) {
        document.getElementById('scan-btn').disabled = false;
      }
    } else {
      document.getElementById('ollama-warning').style.display = 'block';
      document.getElementById('scan-btn').disabled = true;
    }
  } catch (e) {
    document.getElementById('ollama-warning').style.display = 'block';
    document.getElementById('scan-btn').disabled = true;
  }
}

checkOllama();
setInterval(checkOllama, 3000);

document.getElementById('select-folder-btn').addEventListener('click', async () => {
  selectedPath = await window.electronAPI.selectFolder();
  if (selectedPath) {
    selectedFolder = selectedPath;
    document.getElementById('selected-folder-path').innerText = selectedPath;
    checkOllama(); // Re-evaluate button state
  }
});

document.getElementById('scan-btn').addEventListener('click', async () => {
  if (!selectedFolder) return;
  
  document.getElementById('scan-btn').disabled = true;
  document.getElementById('status-container').style.display = 'block';
  
  try {
    const response = await fetch('http://127.0.0.1:8765/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ folder_path: selectedFolder })
    });
    
    if (response.ok) {
      const data = await response.json();
      window.location.href = `progress.html?scan_id=${data.scan_id}`;
    } else {
      const err = await response.json();
      alert(`Scan failed: ${err.detail}`);
      document.getElementById('scan-btn').disabled = false;
      document.getElementById('status-container').style.display = 'none';
    }
  } catch (e) {
    alert(`Failed to connect to backend: ${e.message}`);
    document.getElementById('scan-btn').disabled = false;
    document.getElementById('status-container').style.display = 'none';
  }
});
