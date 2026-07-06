async function loadQuarantine() {
  const tbody = document.getElementById('quarantine-list');
  try {
    const res = await fetch(`http://127.0.0.1:8765/quarantine`);
    if (res.ok) {
      const records = await res.json();
      tbody.innerHTML = '';
      
      if (records.length === 0) {
        tbody.innerHTML = "<tr><td colspan='3'>No files in quarantine.</td></tr>";
        return;
      }
      
      records.forEach(q => {
        const tr = document.createElement('tr');
        const date = new Date(q.quarantined_at).toLocaleString();
        tr.innerHTML = `
          <td style="word-break: break-all; font-family: monospace; font-size: 0.9em;">${q.original_path}</td>
          <td>${date}</td>
          <td><button class="secondary" onclick="restoreFile(${q.id}, this)">Restore</button></td>
        `;
        tbody.appendChild(tr);
      });
    } else {
      tbody.innerHTML = "<tr><td colspan='3'>Failed to load quarantine records.</td></tr>";
    }
  } catch(e) {
    tbody.innerHTML = `<tr><td colspan='3'>Connection error: ${e.message}</td></tr>`;
  }
}

async function restoreFile(qId, btnElement) {
  btnElement.disabled = true;
  btnElement.innerText = "Restoring...";
  
  try {
    const res = await fetch(`http://127.0.0.1:8765/quarantine/${qId}/restore`, { method: 'POST' });
    if (res.ok) {
      btnElement.parentElement.parentElement.remove();
      const tbody = document.getElementById('quarantine-list');
      if (tbody.children.length === 0) {
        tbody.innerHTML = "<tr><td colspan='3'>No files in quarantine.</td></tr>";
      }
    } else {
      alert("Failed to restore file.");
      btnElement.disabled = false;
      btnElement.innerText = "Restore";
    }
  } catch(e) {
    alert("Connection error.");
    btnElement.disabled = false;
    btnElement.innerText = "Restore";
  }
}

loadQuarantine();
