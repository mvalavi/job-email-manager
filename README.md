# Job Email Manager

A portable Windows desktop application for creating reusable job application emails, managing attachments, and sending one independently personalized Gmail message per recipient.

## Run from source

```powershell
python -m pip install -r requirements.txt
cd job_email_manager
python main.py
```

On first launch, create a master password. Application data defaults to `%LOCALAPPDATA%\JobEmailManager`. Use **Settings > Move App Data** to copy it to another drive or folder. The original data is retained as a backup.

The master password is never stored in plaintext. The app stores an Argon2 password verifier and encrypts the vault contents with AES-256-GCM.

## Gmail OAuth setup

1. Create an OAuth 2.0 Desktop Client in Google Cloud Console.
2. Download the client JSON file.
3. Open **Settings**, use **Browse** to choose the client JSON, then click **Connect Gmail Account**.
4. Complete the browser authorization flow. The selected JSON path is saved for future connections.

The application requests only `https://www.googleapis.com/auth/gmail.send`.

## Build a Windows executable

```powershell
python -m pip install pyinstaller
pyinstaller --clean build.spec
```

The executable is written to `dist\JobEmailManager.exe` and uses the local app-data directory for database, attachments, vault, and logs.
