const { app, BrowserWindow, ipcMain, dialog } = require('electron');
const path = require('path');
const { spawn } = require('child_process');

let mainWindow;
let pythonProcess;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1000,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
    }
  });

  // Load the Phase 5 minimal UI
  mainWindow.loadFile('renderer/home.html');
}

const fs = require('fs');

function startBackend() {
  const isWin = process.platform === 'win32';
  
  // 1. Check if packaged backend.exe exists (Production)
  const packagedBackendPath = path.join(__dirname, 'backend.exe');
  
  // 2. Fallback to local python script (Development)
  const devPythonExecutable = path.join(__dirname, '..', 'backend', '.venv', isWin ? 'Scripts' : 'bin', isWin ? 'python.exe' : 'python');
  const devBackendPath = path.join(__dirname, '..', 'backend', 'main.py');
  
  if (fs.existsSync(packagedBackendPath)) {
    console.log("Starting packaged backend:", packagedBackendPath);
    pythonProcess = spawn(packagedBackendPath, [], {
      cwd: path.dirname(packagedBackendPath)
    });
  } else {
    console.log("Starting development backend:", devBackendPath);
    pythonProcess = spawn(devPythonExecutable, [devBackendPath], {
      cwd: path.join(__dirname, '..', 'backend')
    });
  }

  pythonProcess.stdout.on('data', (data) => {
    console.log(`Backend stdout: ${data}`);
  });

  pythonProcess.stderr.on('data', (data) => {
    console.error(`Backend stderr: ${data}`);
  });

  pythonProcess.on('close', (code) => {
    console.log(`Backend process exited with code ${code}`);
  });
}

app.whenReady().then(() => {
  startBackend();
  createWindow();

  ipcMain.handle('dialog:openDirectory', async () => {
    const { canceled, filePaths } = await dialog.showOpenDialog(mainWindow, {
      properties: ['openDirectory']
    });
    if (canceled) {
      return null;
    } else {
      return filePaths[0];
    }
  });

  app.on('activate', function () {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', function () {
  if (process.platform !== 'darwin') app.quit();
});

app.on('will-quit', () => {
  if (pythonProcess) {
    console.log('Killing backend process...');
    pythonProcess.kill();
  }
});
