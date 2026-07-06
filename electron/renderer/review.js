const urlParams = new URLSearchParams(window.location.search);
const scanId = urlParams.get('scan_id');

function formatBytes(bytes, decimals = 2) {
  if (!+bytes) return '0 Bytes';
  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB', 'PB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`;
}

async function loadPlan() {
  try {
    const res = await fetch(`http://127.0.0.1:8765/plan/${scanId}`);
    if (res.ok) {
      const data = await res.json();
      const plan = data.plan;
      
      document.getElementById('savings-text').innerText = `${(data.savings / (1024*1024)).toFixed(2)} MB`;
      document.getElementById('taxonomy-text').innerText = plan.proposed_taxonomy || 'No reorganization proposed.';
      
      // Render Chart
      const ctx = document.getElementById('savingsChart').getContext('2d');
      let totalDeleted = 0;
      let totalCompressed = 0;
      
      if (plan.delete_candidates) {
        totalDeleted = plan.delete_candidates.reduce((acc, c) => acc + (c.estimated_savings_bytes || c.size || 0), 0);
      }
      if (plan.compress_candidates) {
        totalCompressed = plan.compress_candidates.reduce((acc, c) => acc + (c.estimated_savings_bytes || (c.size * 0.5) || 0), 0);
      }
      
      new Chart(ctx, {
        type: 'doughnut',
        data: {
          labels: ['Savings from Deletion', 'Savings from Compression'],
          datasets: [{
            data: [totalDeleted, totalCompressed],
            backgroundColor: ['#ef4444', '#f59e0b'],
            borderWidth: 0,
            hoverOffset: 4
          }]
        },
        options: {
          plugins: {
            legend: { position: 'bottom', labels: { color: '#9ca3af' } }
          },
          cutout: '70%'
        }
      });
      
      const delList = document.getElementById('delete-list');
      if (plan.delete_candidates && plan.delete_candidates.length > 0) {
        document.querySelector('#delete-table').parentElement.querySelector('h2').innerText = `Delete Candidates (Quarantine) - ${plan.delete_candidates.length} files`;
        plan.delete_candidates.forEach(c => {
          const isImage = c.mime_type && c.mime_type.startsWith('image/');
          const preview = isImage 
            ? `<img src="http://127.0.0.1:8765/thumbnail/${c.file_id}" class="thumbnail" />` 
            : `<div class="file-icon">📄</div>`;
          
          const savings = c.estimated_savings_bytes || c.size;
          const tr = document.createElement('tr');
          tr.innerHTML = `
            <td class="checkbox-cell"><input type="checkbox" checked data-id="${c.file_id}" class="delete-checkbox"></td>
            <td class="preview-cell">${preview}</td>
            <td class="filename-cell" title="${c.path}">${c.filename || 'Unknown'}</td>
            <td class="size-cell">${formatBytes(c.size)}</td>
            <td class="savings-cell" style="color: #ef4444;">+${formatBytes(savings)}</td>
            <td class="type-cell">${c.mime_type || 'unknown'}</td>
            <td>${c.rationale}</td>
          `;
          delList.appendChild(tr);
        });
      } else {
        delList.innerHTML = "<tr><td colspan='7'>No delete candidates</td></tr>";
      }
      
      const compList = document.getElementById('compress-list');
      if (plan.compress_candidates && plan.compress_candidates.length > 0) {
        document.querySelector('#compress-table').parentElement.querySelector('h2').innerText = `Compress Candidates - ${plan.compress_candidates.length} files`;
        plan.compress_candidates.forEach(c => {
          const isVideo = c.mime_type && c.mime_type.startsWith('video/');
          const preview = isVideo 
            ? `<div class="file-icon" style="background:#ef4444;">🎬</div>` 
            : `<img src="http://127.0.0.1:8765/thumbnail/${c.file_id}" class="thumbnail" onerror="this.outerHTML='<div class=\\'file-icon\\'>📄</div>'" />`;
          
          const savings = c.estimated_savings_bytes || (c.size * 0.5);
          const tr = document.createElement('tr');
          tr.innerHTML = `
            <td class="checkbox-cell"><input type="checkbox" checked data-id="${c.file_id}" class="compress-checkbox"></td>
            <td class="preview-cell">${preview}</td>
            <td class="filename-cell" title="${c.path}">${c.filename || 'Unknown'}</td>
            <td class="size-cell">${formatBytes(c.size)}</td>
            <td class="savings-cell" style="color: #f59e0b;">+${formatBytes(savings)}</td>
            <td class="type-cell">${c.mime_type || 'unknown'}</td>
            <td>${c.rationale}</td>
          `;
          compList.appendChild(tr);
        });
      } else {
        compList.innerHTML = "<tr><td colspan='7'>No compress candidates</td></tr>";
      }
      
    } else {
      let errorMsg = "Failed to load plan.";
      if (res.status === 404) {
        errorMsg = "The AI failed to generate an Action Plan. This usually happens if you scan too many files at once and hit the free-tier API rate limits (e.g., 5 requests per minute limit). Try scanning a smaller folder with fewer than 5 files to test the app!";
      }
      document.querySelector('.container').innerHTML = `
        <h1>Oops! AI Quota Exceeded</h1>
        <p style="color: #ef4444; font-weight: 600;">${errorMsg}</p>
        <button onclick="window.location.href='home.html'" style="margin-top: 20px;">Go Back</button>
      `;
    }
  } catch(e) {
    document.querySelector('.container').innerHTML = `
      <h1>Connection Error</h1>
      <p style="color: #ef4444;">${e}</p>
      <button onclick="window.location.href='home.html'" style="margin-top: 20px;">Go Back</button>
    `;
  }
}

document.getElementById('apply-btn').addEventListener('click', async () => {
  document.getElementById('apply-btn').disabled = true;
  document.getElementById('cancel-btn').disabled = true;
  document.getElementById('status-container').style.display = 'block';
  
  const approvedFileIds = [];
  const rejectedFileIds = [];
  
  document.querySelectorAll('.delete-checkbox').forEach(cb => {
    if (cb.checked) approvedFileIds.push(parseInt(cb.dataset.id));
    else rejectedFileIds.push(parseInt(cb.dataset.id));
  });
  
  document.querySelectorAll('.compress-checkbox').forEach(cb => {
    if (cb.checked) approvedFileIds.push(parseInt(cb.dataset.id));
    else rejectedFileIds.push(parseInt(cb.dataset.id));
  });

  try {
    const res = await fetch(`http://127.0.0.1:8765/apply/${scanId}`, { 
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ approved_file_ids: approvedFileIds, rejected_file_ids: rejectedFileIds })
    });
    if (res.ok) {
      const reportRes = await fetch(`http://127.0.0.1:8765/report/${scanId}`);
      if (reportRes.ok) {
        window.location.href = `report.html?scan_id=${scanId}`;
      } else {
         alert("Applied successfully, but failed to fetch report.");
      }
    } else {
      alert("Failed to apply plan");
      document.getElementById('apply-btn').disabled = false;
      document.getElementById('cancel-btn').disabled = false;
      document.getElementById('status-container').style.display = 'none';
    }
  } catch(e) {
    alert(`Connection error: ${e}`);
    document.getElementById('apply-btn').disabled = false;
    document.getElementById('cancel-btn').disabled = false;
    document.getElementById('status-container').style.display = 'none';
  }
});

document.getElementById('cancel-btn').addEventListener('click', () => {
  window.location.href = 'home.html';
});

loadPlan();
