# Hydra API Key: Everything Explained

## 🎯 **Quick Answer**

**Q: Is an API key needed?**

| Scenario | API Key | Why |
|----------|---------|-----|
| **Original web app** | ❌ NO | Had hardcoded credentials |
| **IntelliAide library** | ✅ YES | User must provide credentials |
| **Mock demo** | ❌ NO | Doesn't call Hydra API |

---

## 🔍 **Deep Dive: How the Web App Worked**

### **Hardcoded Credentials**
```python
CLIENT_ID = "251e51e5-a80a-4cf4-8543-051aa196e44d"
CLIENT_SECRET = "qTNR50Z87C5R5OeUIvAQwmWAslr47l3H"
```

These are **Red Hat's official application credentials** that were:
- Registered by Red Hat
- Given to the IntelliAide web application
- Built into the server code

### **How It Worked**
1. User enters case number in browser
2. Web server fetches SSO token using these hardcoded credentials
3. Web server uses token to download from Hydra
4. Web server extracts and analyzes
5. Browser shows results

**User never needed a key because the server already had credentials.**

---

## 📦 **Why Library Needs API Key**

The library is **decentralized** - runs on user's machine, not a central server.

```
Web App:
  User → Browser → Server (has credentials) → Hydra API
  
Library:
  User → Local code (needs credentials) → Hydra API
```

**User must provide credentials because their code runs locally.**

---

## 🔑 **How to Get Hydra API Key**

### **Option 1: Red Hat API Token** (Recommended)
```bash
# Go to Red Hat access.redhat.com
# → Account Settings
# → API Tokens
# → Generate new token
# → Copy the token

export HYDRA_API_KEY="your-token-here"
```

### **Option 2: Service Account Token**
```bash
# If your organization has a service account
# Get token from your admin
export HYDRA_API_KEY="service-account-token"
```

### **Option 3: OAuth Flow** (Advanced)
```python
# If you want to avoid storing API keys
# Implement OAuth like the web app did
from Hydra_Access_download import _fetch_sso_token

token = _fetch_sso_token(CLIENT_ID, CLIENT_SECRET)
# Use token temporarily (1 hour expiry)
```

---

## 🛠️ **Using API Key with IntelliAide**

### **Method 1: Environment Variable**
```bash
export HYDRA_API_KEY="your-token"
python demo_hydra_e2e.py 01234567
```

### **Method 2: Pass to Constructor**
```python
from intelliaide import HydraClient

client = HydraClient(api_key="your-token")
mg_path = client.download_must_gather("01234567")
```

### **Method 3: Configuration File**
```python
# config.json
{
    "hydra_api_key": "your-token",
    "vertex_ai": { ... }
}

config = IntelliAideConfig.from_file("config.json")
client = HydraClient(api_key=config.hydra_api_key)
```

---

## 🚫 **NOT Needed For**

### **Mock Demo**
```bash
# No API key needed
python demo_hydra_e2e_mock.py RH-01234567
```

### **Offline Analysis**
```bash
# Already have must-gather files locally
python demo.py  # Analyzes existing files
```

### **Testing on Pen Drive**
```bash
# Pre-download files to Pen Drive
# Run demo locally (no internet/key needed)
```

---

## ⚠️ **Security Best Practices**

### **DO ✅**
```bash
# Store in env var
export HYDRA_API_KEY="..."

# Or in .env file (git-ignored)
echo "HYDRA_API_KEY=..." > .env
```

### **DON'T ❌**
```bash
# Don't hardcode in code
HYDRA_API_KEY = "..."  # BAD!

# Don't commit to git
git add config.json  # If it has API key

# Don't share in logs
print(f"Key: {api_key}")  # BAD!
```

### **Secure Approach**
```python
import os
from dotenv import load_dotenv

load_dotenv()  # Load from .env
api_key = os.environ.get("HYDRA_API_KEY")

if not api_key:
    raise ValueError("HYDRA_API_KEY not set")

client = HydraClient(api_key=api_key)
```

---

## 🔄 **Comparison: Web App vs Library Architecture**

### **Web App (Original)**
```
Browser
  ↓
Web Server (has CLIENT_ID + CLIENT_SECRET hardcoded)
  ├─ Gets SSO token
  ├─ Downloads from Hydra
  ├─ Extracts & analyzes
  └─ Returns results to browser
  
User provides: Case number only ✅
Server provides: Credentials
```

### **Library (IntelliAide)**
```
User's Script/CLI
  ↓
IntelliAide Library (needs HYDRA_API_KEY)
  ├─ Downloads from Hydra using user's key
  ├─ Extracts locally
  ├─ Analyzes with LLM
  └─ Returns results
  
User provides: Case number + API key
Library provides: Pipeline automation
```

### **Mock Demo**
```
User's Script/CLI
  ↓
Demo Script (no API calls)
  ├─ Uses local test files
  ├─ Analyzes with LLM
  └─ Returns results
  
User provides: Case number (ignored, uses test data)
No credentials needed ✅
```

---

## 📋 **Credential Types Explained**

### **Red Hat CLIENT_ID + CLIENT_SECRET**
- Used by: Web apps (backend)
- Type: OAuth2 credentials
- How: Exchange for access token
- Valid: Until revoked by Red Hat
- Example: `CLIENT_ID = "251e51e5-..."`

### **Red Hat API Token**
- Used by: CLI tools, scripts, individuals
- Type: Bearer token
- How: Use directly in API calls
- Valid: Until user revokes or password changes
- Example: `Authorization: Bearer token-xxx`

### **Service Account Token**
- Used by: Automated systems (CI/CD, bots)
- Type: Bearer token (service account)
- How: Use like regular API token
- Valid: Until service account is deleted
- Example: `Authorization: Bearer service-token-xxx`

---

## 🎓 **Why This Design?**

### **Web App Approach**
✅ Users don't manage credentials
✅ Single point of authentication
❌ Complex setup
❌ Server must run continuously

### **Library Approach**
✅ Decentralized, can run anywhere
✅ Simple deployment
❌ Users must manage credentials
⚠️ Keys can be leaked if not careful

### **Mock Demo Approach**
✅ No credentials at all
✅ Perfect for testing
✅ Works offline
❌ Can't access real cases

---

## 🚀 **For Pen Drive Deployment**

### **Scenario: Analyze offline**
```bash
# 1. On a computer with internet + API key:
export HYDRA_API_KEY="your-key"
python demo_hydra_e2e.py 01234567
# This downloads must-gather files

# 2. Copy results to Pen Drive:
cp -r Results/<timestamp>/<case_number> /media/usb/

# 3. On Pen Drive computer (no internet):
python demo_hydra_e2e_mock.py <case_number>
# Uses files on Pen Drive, no API key needed
```

### **Scenario: Share pre-downloaded data**
```bash
# 1. Pre-download must-gather files
# 2. Put on Pen Drive
# 3. Users run:
export MUST_GATHER_PATH="/media/usb/must-gather/"
python demo.py
# Analyzes what's already there
```

---

## 📊 **Decision Tree**

```
Do you have a web UI with a backend server?
├─ YES
│  └─ Option 1: Store credentials in server (like web app)
│     └─ No API key needed for users
│
└─ NO
   └─ Are you running IntelliAide locally?
      ├─ YES, need real cases
      │  └─ Option 2: Get Hydra API key
      │     └─ API key required (HYDRA_API_KEY env var)
      │
      └─ YES, testing/offline
         └─ Option 3: Use mock demo
            └─ No API key needed
```

---

## 📝 **Summary**

| Aspect | Answer |
|--------|--------|
| **Did web app need API key?** | ❌ No (had hardcoded credentials) |
| **Does library need API key?** | ✅ Yes (users provide via env var) |
| **Does mock demo need API key?** | ❌ No (uses local files) |
| **Type of credential** | Red Hat Bearer token or OAuth2 |
| **Where to get it** | https://access.redhat.com/accounts/api-tokens |
| **How to use it** | `export HYDRA_API_KEY="..."` or pass to constructor |
| **For Pen Drive** | Pre-download once, share on USB (no key needed on Pen Drive) |
| **Is it secure to hardcode?** | ❌ No, always use environment variables |

