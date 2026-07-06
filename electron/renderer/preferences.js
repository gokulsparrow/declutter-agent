async function loadPreferences() {
  const tbody = document.getElementById('pref-list');
  try {
    const res = await fetch(`http://127.0.0.1:8765/preferences`);
    if (res.ok) {
      const records = await res.json();
      tbody.innerHTML = '';
      
      if (records.length === 0) {
        tbody.innerHTML = "<tr><td colspan='2'>No preferences learned yet.</td></tr>";
        return;
      }
      
      records.forEach(p => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td style="font-size: 1.05em; font-weight: 500;">${p.pattern}</td>
          <td><button class="secondary" style="border-color: var(--danger-color); color: var(--danger-color);" onclick="deletePref(${p.id}, this)">Forget</button></td>
        `;
        tbody.appendChild(tr);
      });
    } else {
      tbody.innerHTML = "<tr><td colspan='2'>Failed to load preferences.</td></tr>";
    }
  } catch(e) {
    tbody.innerHTML = `<tr><td colspan='2'>Connection error: ${e.message}</td></tr>`;
  }
}

async function deletePref(pId, btnElement) {
  btnElement.disabled = true;
  btnElement.innerText = "Forgetting...";
  
  try {
    const res = await fetch(`http://127.0.0.1:8765/preferences/${pId}`, { method: 'DELETE' });
    if (res.ok) {
      btnElement.parentElement.parentElement.remove();
      const tbody = document.getElementById('pref-list');
      if (tbody.children.length === 0) {
        tbody.innerHTML = "<tr><td colspan='2'>No preferences learned yet.</td></tr>";
      }
    } else {
      alert("Failed to delete rule.");
      btnElement.disabled = false;
      btnElement.innerText = "Forget";
    }
  } catch(e) {
    alert("Connection error.");
    btnElement.disabled = false;
    btnElement.innerText = "Forget";
  }
}

loadPreferences();
