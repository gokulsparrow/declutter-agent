const urlParams = new URLSearchParams(window.location.search);
const scanId = urlParams.get('scan_id');

function formatBytesVal(bytes, decimals = 2) {
  if (!+bytes) return 0;
  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(dm));
}

async function loadReport() {
  try {
    const res = await fetch(`http://127.0.0.1:8765/report/${scanId}`);
    if (res.ok) {
      const data = await res.json();
      document.getElementById('report-text').innerText = data.summary;
      
      const stats = data.stats;
      
      // Chart 1: Space Savings
      const ctxSavings = document.getElementById('savingsChart').getContext('2d');
      new Chart(ctxSavings, {
        type: 'doughnut',
        data: {
          labels: ['Space Saved (MB)', 'Space Kept (MB)'],
          datasets: [{
            data: [
              formatBytesVal(stats.saved_bytes), 
              formatBytesVal(stats.total_scanned_bytes - stats.saved_bytes)
            ],
            backgroundColor: ['#10b981', '#3b82f6'],
            borderWidth: 0
          }]
        },
        options: {
          plugins: {
            legend: { labels: { color: '#fff' } }
          }
        }
      });
      
      // Chart 2: Actions Taken
      const ctxActions = document.getElementById('actionsChart').getContext('2d');
      new Chart(ctxActions, {
        type: 'bar',
        data: {
          labels: ['Deleted/Quarantined', 'Compressed'],
          datasets: [{
            label: 'Files Processed',
            data: [stats.deleted_count, stats.compressed_count],
            backgroundColor: ['#ef4444', '#f59e0b'],
            borderWidth: 0
          }]
        },
        options: {
          plugins: {
            legend: { display: false }
          },
          scales: {
            y: { ticks: { color: '#fff' }, grid: { color: 'rgba(255,255,255,0.1)' } },
            x: { ticks: { color: '#fff' }, grid: { display: false } }
          }
        }
      });

    } else {
      document.getElementById('report-text').innerText = "Failed to load report.";
      document.getElementById('report-text').style.color = "var(--danger-color)";
    }
  } catch (e) {
    document.getElementById('report-text').innerText = `Connection error: ${e.message}`;
    document.getElementById('report-text').style.color = "var(--danger-color)";
  }
}

loadReport();
