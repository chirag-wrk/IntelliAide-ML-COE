# Hydra API Analysis: How IntelliAide Integrates Download Flow

## 📋 Overview

The web application used **`Hydra-Access-download.py`** to download must-gather files from Red Hat. IntelliAide's library version wraps this same logic in the `HydraClient` class.

---

## 🔐 API Authentication Flow

### **Original Web App** (`Hydra-Access-download.py`)

```python
# Step 1: Get SSO Token (NO user API key needed! Uses Red Hat's client credentials)
token_response = _fetch_sso_token(CLIENT_ID, CLIENT_SECRET)
TOKEN = token_response.get("access_token")

# Step 2: List attachments for a case
data = get_attachments(case_number, TOKEN)

# Step 3: Download the must-gather file
download_attachment(case_number, attachment_uuid, TOKEN, filename)
```

**Key insight:** The script uses **hardcoded Red Hat credentials**:
```python
CLIENT_ID = "251e51e5-a80a-4cf4-8543-051aa196e44d"
CLIENT_SECRET = "qTNR50Z87C5R5OeUIvAQwmWAslr47l3H"
```

These are **application credentials**, not user credentials. They authenticate the **IntelliAide web app itself** to Red Hat's API.

---

## 🏗️ How IntelliAide Library Wraps It

IntelliAide's `HydraClient` follows the same 3-step pattern:

```python
# src/intelliaide/hydra_client.py

class HydraClient:
    def __init__(self, api_key: Optional[str] = None):
        # Can use either:
        # 1. Hardcoded app credentials (like web app did)
        # 2. User-provided API key from HYDRA_API_KEY env var
        
    def download_must_gather(self, case_number: str) -> str:
        # Step 1: Get token
        # Step 2: List attachments
        # Step 3: Find must-gather tarball
        # Step 4: Download & extract
        # Step 5: Return local path
```

---

## ❓ **IS AN API KEY NEEDED?**

### **Answer: It Depends on Deployment Model**

| Scenario | API Key Needed? | How It Works |
|----------|---|---|
| **Web App (Original)** | ❌ NO | Uses hardcoded app credentials (CLIENT_ID + CLIENT_SECRET) |
| **Library User (Your Code)** | ✅ YES | Must provide `HYDRA_API_KEY` environment variable |
| **Mock Demo** | ❌ NO | Doesn't call API at all, uses local files |

---

## 🌐 **Web App Architecture** (How It Actually Worked)

The **original web application workflow**:

```
User (Frontend)
    ↓ Browser
Web Server (Backend - Python)
    ├─ Has hardcoded credentials (CLIENT_ID, CLIENT_SECRET)
    ├─ User enters case number
    ├─ Calls Hydra API internally
    ├─ Downloads must-gather
    ├─ Stores temporarily on server
    └─ Streams to user's browser
```

**Key:** The web server had its own Red Hat credentials built-in. Users never needed to provide a key.

---

## 📚 **Authentication Methods**

### **Method 1: SSO Token (Web App Used This)**
```python
# Get token from Red Hat SSO
token = _fetch_sso_token(CLIENT_ID, CLIENT_SECRET)

# Use token to access API
headers = {"Authorization": f"Bearer {token}"}
```

**Who uses it:** Backend servers with credentials
**Credentials needed:** CLIENT_ID + CLIENT_SECRET (hardcoded or from secure config)

### **Method 2: API Key Bearer Token (Library Users)**
```python
# Already have a token/key
api_key = os.environ["HYDRA_API_KEY"]

# Use directly
headers = {"Authorization": f"Bearer {api_key}"}
```

**Who uses it:** CLI tools, scripts, automated systems
**Credentials needed:** Pre-generated API key

---

## 🎯 **IntelliAide Library Design Choices**

The library is designed to support BOTH methods:

### **Option 1: For Backend/Web Service**
```python
# If you're running IntelliAide as a service with credentials
# you could hardcode them like the web app did
client = HydraClient(api_key="your-credential-here")
```

### **Option 2: For CLI/Scripts**
```python
# Users provide their own key via environment
# HYDRA_API_KEY=... python my_script.py
client = HydraClient()  # Reads from env
```

### **Option 3: For Testing (No API Key)**
```python
# Just use the mock demo
python demo_hydra_e2e_mock.py case-number
# No API key needed, uses local files
```

---

## 🔄 **Full API Flow (What Happens Inside)**

```
1. SSO AUTHENTICATION
   POST https://sso.redhat.com/auth/realms/redhat-external/protocol/openid-connect/token
   ├─ Body: grant_type=client_credentials, scope=api.customer_case_management
   ├─ Auth: Basic <base64(CLIENT_ID:CLIENT_SECRET)>
   └─ Response: {"access_token": "...", "expires_in": 3600}

2. LIST ATTACHMENTS
   GET https://access.redhat.com/hydra/rest/cases/{case_number}/attachments
   ├─ Header: Authorization: Bearer {access_token}
   └─ Response: [{"uuid": "...", "fileName": "must-gather.tar.gz"}, ...]

3. FIND MUST-GATHER
   ├─ Filter attachments for "must-gather" or ".tar.gz"
   └─ Get UUID of the tarball

4. DOWNLOAD FILE
   GET https://attachments.access.redhat.com/hydra/rest/cases/{case_number}/attachments/{uuid}
   ├─ Header: Authorization: Bearer {access_token}
   ├─ Response: (streamed binary data, 1MB chunks)
   └─ Save to disk

5. EXTRACT
   ├─ Detect compression (tar.gz, zip, etc.)
   ├─ Extract to local directory
   └─ Return path

6. RETURN PATH
   return "/path/to/extracted/must-gather"
```

---

## 📊 **Comparison: Web App vs Library vs Mock**

| Feature | Web App | IntelliAide Lib | Mock Demo |
|---------|---------|---|---|
| **Download from Red Hat** | ✅ Yes | ✅ Yes (if key provided) | ❌ No (uses local) |
| **API Key Needed** | ❌ No (hardcoded) | ✅ Yes (env var) | ❌ No |
| **User Provides Credentials** | ❌ No | ✅ Yes | ❌ No |
| **Works Offline** | ❌ No | ❌ No | ✅ Yes |
| **Good For Testing** | ❌ No | ❌ No | ✅ Yes |
| **Can Access Real Cases** | ✅ Yes | ✅ Yes | ❌ Test data only |
| **Suitable for Pen Drive** | ❌ No | ✅ Yes | ✅ Yes |

---

## 🎓 **How the Web App Flow Worked**

### **User Perspective**
```
1. User opens web app
2. User enters Red Hat case number: "01234567"
3. User clicks "Analyze"
4. Web app server:
   - Fetches token using its own credentials
   - Downloads must-gather from Red Hat
   - Extracts files
   - Analyzes with LLM
   - Shows results in browser
5. User sees analysis
```

### **Technical Perspective**
```
Browser Request
    ↓
Flask/Django Server (Has credentials built-in)
    ├─ User enters case: "01234567"
    ├─ Server calls: Hydra API (with CLIENT_ID + CLIENT_SECRET)
    ├─ Hydra returns: SSO token
    ├─ Server calls: Hydra API (with token)
    ├─ Hydra returns: List of attachments
    ├─ Server downloads: must-gather.tar.gz
    ├─ Server extracts: YAML + log files
    ├─ Server runs: IntelliAide pipeline
    ├─ Server processes: Analysis with LLM
    └─ Browser displays: Results
```

---

## 🔧 **Migrating Web App to Library**

If you want to convert the web app to use IntelliAide library:

### **Before (Web App with Hydra-Access-download.py)**
```python
from Hydra_Access_download import download_attachment

case_number = request.form['case_number']
token = _fetch_sso_token(CLIENT_ID, CLIENT_SECRET)
attachments = get_attachments(case_number, token)
download_attachment(case_number, attachment_uuid, token, "/tmp/file.tar.gz")

# Extract manually
# Run analysis manually
```

### **After (Using IntelliAide Library)**
```python
import intelliaide

case_number = request.form['case_number']

# Single call handles: download + extract + return path
client = intelliaide.HydraClient()
mg_path = client.download_must_gather(case_number)

# Then use library API
results = intelliaide.analyze_data(
    session=session,
    files=files,
    must_gather_path=mg_path,
    config=config
)
```

---

## 🔑 **Getting a Hydra API Key**

If you want to use IntelliAide library with real Red Hat cases:

1. **Option A: Use existing credentials**
   ```python
   # If your organization has Red Hat credentials
   client = HydraClient(api_key="your-org-api-key")
   ```

2. **Option B: Generate personal key**
   - Log in to https://access.redhat.com
   - Go to Account Settings → API Tokens
   - Generate new API token
   - Export: `export HYDRA_API_KEY="..."`

3. **Option C: Use web app credentials**
   - If you still have the web app's CLIENT_ID + CLIENT_SECRET
   - You could modify IntelliAide to use OAuth flow like Hydra-Access-download.py

---

## 📌 **For Pen Drive Deployment**

Since you mentioned Pen Drive scenarios:

```python
# On Pen Drive, you could:
# 1. Pre-download must-gather files (offline, no API key needed)
# 2. Include them on the Pen Drive
# 3. Run demo on Pen Drive locally

python demo_hydra_e2e_mock.py <case_number>
# Uses local files on Pen Drive, no internet/API key needed
```

---

## ✅ **Summary**

| Question | Answer |
|----------|--------|
| **Is API key needed?** | ✅ Yes, for real Hydra downloads. But NOT for testing (mock demo works offline) |
| **What kind of API key?** | Red Hat case management token |
| **Where to get it?** | From https://access.redhat.com account settings |
| **How web app avoided it?** | Hardcoded app credentials (CLIENT_ID + CLIENT_SECRET) |
| **How library handles it?** | Accepts HYDRA_API_KEY environment variable |
| **Can I use web app credentials?** | Yes, if you modify to use OAuth flow (more complex) |
| **Best for development?** | Use mock demo (no API key) |
| **Best for production?** | Use real Hydra with API key |

