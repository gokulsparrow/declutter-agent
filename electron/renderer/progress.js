const urlParams = new URLSearchParams(window.location.search);
const scanId = urlParams.get('scan_id');

async function pollStatus() {
  try {
    const res = await fetch(`http://127.0.0.1:8765/scan/${scanId}/status`);
    if (res.ok) {
      const data = await res.json();
      document.getElementById('status-text').innerText = data.status;
      
      if (data.status === "complete") {
        window.location.href = `review.html?scan_id=${scanId}`;
      } else if (data.status === "error") {
        document.getElementById('status-text').innerText = "An error occurred during the scan.";
        document.getElementById('status-text').style.color = "var(--danger-color)";
      } else {
        setTimeout(pollStatus, 1000);
      }
    } else {
      setTimeout(pollStatus, 1000);
    }
  } catch (e) {
    document.getElementById('status-text').innerText = "Connection error...";
    setTimeout(pollStatus, 2000);
  }
}

pollStatus();
