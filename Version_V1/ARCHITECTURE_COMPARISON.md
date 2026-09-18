# Architecture Comparison: Web App vs Library

## 🏛️ **WEB APPLICATION ARCHITECTURE** (Original)

```
┌─────────────────────────────────────────────────────────────────┐
│                     BROWSER (User Interface)                    │
│  [Enter case number] → [Click Analyze] → [See Results]        │
└────────────────────────┬────────────────────────────────────────┘
                         │ HTTP Request
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│              WEB SERVER (Flask/Django/FastAPI)                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Hardcoded Credentials:                                        │
│  ├─ CLIENT_ID = "251e51e5-..."                                │
│  └─ CLIENT_SECRET = "qTNR50Z87C5R..."                         │
│                                                                 │
│  Step 1: Receive case number from user (no auth needed)       │
│  Step 2: Fetch SSO token using hardcoded credentials          │
│  Step 3: Call Hydra API to list attachments                   │
│  Step 4: Download must-gather tarball                         │
│  Step 5: Extract on server                                    │
│  Step 6: Run IntelliAide analysis                             │
│  Step 7: Return results to browser                            │
│                                                                 │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────┴───────────────┐
         ↓                               ↓
    ┌─────────────┐              ┌──────────────┐
    │ Red Hat SSO │              │ Hydra API    │
    │ (Trusted)   │              │ (Trusted)    │
    └─────────────┘              └──────────────┘
         ↑                               ↑
         │ Uses app credentials          │ Bearer token
         └───────────────────────────────┘

Key: Web server acts as proxy. User never handles credentials.
```

---

## 📦 **LIBRARY ARCHITECTURE** (IntelliAide)

```
┌────────────────────────────────────────────────────────────────┐
│                  USER CODE / CLI SCRIPT                        │
│                                                                │
│  from intelliaide import HydraClient                          │
│  client = HydraClient()  # Reads HYDRA_API_KEY from env      │
│  mg_path = client.download_must_gather("01234567")           │
│                                                                │
└────────────────────┬───────────────────────────────────────────┘
                     │
                     │ Calls HydraClient.download_must_gather()
                     ↓
┌────────────────────────────────────────────────────────────────┐
│            INTELLIAIDE LIBRARY (hydra_client.py)              │
├────────────────────────────────────────────────────────────────┤
│                                                                │
│  User-Provided Credentials:                                  │
│  ├─ HYDRA_API_KEY (from env var or config file)             │
│  └─ OR custom api_key parameter                             │
│                                                                │
│  Step 1: Get API key from environment                         │
│  Step 2: Call Hydra API with bearer token                    │
│  Step 3: List attachments                                     │
│  Step 4: Download must-gather                                │
│  Step 5: Extract locally                                      │
│  Step 6: Return path to user code                            │
│                                                                │
└────────────────────┬───────────────────────────────────────────┘
                     │
                     │ Calls Hydra API
                     ↓
                ┌──────────────┐
                │ Hydra API    │
                │ (Untrusted)  │
                └──────────────┘
                     ↑
                     │ Bearer token (user's API key)
                     │

Key: User code acts as client. User must provide credentials.
```

---

## 🔀 **MOCK DEMO ARCHITECTURE** (No API Call)

```
┌────────────────────────────────────────────────────────────────┐
│                  USER CODE / CLI SCRIPT                        │
│                                                                │
│  python demo_hydra_e2e_mock.py RH-01234567                   │
│                                                                │
└────────────────────┬───────────────────────────────────────────┘
                     │
                     │ Calls get_prashanth_dump()
                     ↓
┌────────────────────────────────────────────────────────────────┐
│             DEMO SCRIPT (demo_hydra_e2e_mock.py)             │
├────────────────────────────────────────────────────────────────┤
│                                                                │
│  No credentials needed!                                       │
│                                                                │
│  Step 1: Look for local Prashanth dump                        │
│  Step 2: If not found, fall back to test fixture              │
│  Step 3: Return local path (no API call)                      │
│  Step 4: Continue with analysis pipeline                      │
│                                                                │
└────────────────────┬───────────────────────────────────────────┘
                     │
                     │ Uses local filesystem
                     ↓
         ┌───────────────────────┐
         │ Local Must-Gather Dir │
         │ tests/fixtures/must_  │
         │ gather/small/         │
         └───────────────────────┘

Key: Completely offline. No network calls. Perfect for testing.
```

---

## 📊 **CREDENTIAL FLOW COMPARISON**

### **Web App (No user API key needed)**
```
User (no credentials)
    ↓
Web Server
    ├─ Has: CLIENT_ID, CLIENT_SECRET (hardcoded/secure storage)
    ├─ Calls: Red Hat SSO → Get token
    ├─ Token valid for: ~1 hour
    ├─ Uses token to: Access Hydra API
    └─ Result: Downloads files for user
```

### **Library (User must provide API key)**
```
User (provides HYDRA_API_KEY env var)
    ↓
IntelliAide Library
    ├─ Has: User's API key from environment
    ├─ Calls: Hydra API directly with key
    ├─ Key valid for: As long as user's subscription
    └─ Result: Downloads files for user
```

### **Mock Demo (No credentials at all)**
```
User (no credentials)
    ↓
Demo Script
    ├─ Looks for: Local files
    ├─ If found: Uses them (no API call)
    ├─ If not found: Uses test fixture
    └─ Result: Analyzes local files
```

---

## 🔐 **Credential Security Comparison**

| Aspect | Web App | Library | Mock Demo |
|--------|---------|---------|-----------|
| **Where credentials stored** | Server code (hardcoded) | User environment | None |
| **User sees credentials** | ❌ No | ✅ Yes (in .env or terminal) | ❌ No |
| **Credentials exposed to users** | ❌ Safe | ⚠️ Risky if not careful | ❌ N/A |
| **Multiple users sharing** | ❌ Can't (server-only) | ✅ Can if same key | ❌ N/A |
| **Key rotation difficulty** | 🟢 Easy (redeploy server) | 🟠 Medium (update env) | 🟢 N/A |
| **Offline capable** | ❌ No | ❌ No | ✅ Yes |

---

## 🚀 **When to Use Each**

### **Use Web App Architecture**
```
✅ Multiple users
✅ Need UI/browser interface  
✅ Server has fixed credentials
✅ Users don't have their own API keys
❌ More complex to deploy
❌ Server must be always running
```

### **Use Library Architecture**
```
✅ CLI tools & scripts
✅ CI/CD pipelines
✅ Individual developers
✅ Each user has their own API key
✅ Can run offline (with mock)
❌ Users must manage credentials
```

### **Use Mock Demo**
```
✅ Testing without credentials
✅ Development & iteration
✅ Pen Drive deployment
✅ Demo scenarios
✅ No network dependency
❌ Can't access real cases
```

---

## 📝 **Converting Web App to Library**

### **Before: Web App Code**
```python
from flask import Flask, request
from Hydra_Access_download import download_attachment

app = Flask(__name__)

@app.route('/analyze', methods=['POST'])
def analyze():
    case_number = request.form['case_number']
    
    # Web server has credentials
    token = _fetch_sso_token(CLIENT_ID, CLIENT_SECRET)
    
    # Download (web server does it)
    download_attachment(case_number, attachment_uuid, token, path)
    
    # Extract manually
    subprocess.run(['tar', '-xzf', path, '-C', tmpdir])
    
    # Run analysis
    results = do_analysis(tmpdir)
    
    return render_template('results.html', results=results)
```

### **After: Library Code**
```python
from flask import Flask, request
import intelliaide

app = Flask(__name__)

@app.route('/analyze', methods=['POST'])
def analyze():
    case_number = request.form['case_number']
    
    # Library does everything
    client = intelliaide.HydraClient(api_key=app.config['HYDRA_API_KEY'])
    mg_path = client.download_must_gather(case_number)
    
    # Run analysis
    session = intelliaide.AnalysisSession()
    results = intelliaide.analyze_data(
        session=session,
        must_gather_path=mg_path,
        files=[...],
        config=config
    )
    
    return render_template('results.html', results=results)
```

**Changes:**
- ❌ Remove manual OAuth flow
- ❌ Remove manual extraction
- ✅ Use `HydraClient` (abstracts API)
- ✅ Use IntelliAide pipeline
- 🔑 Still need `HYDRA_API_KEY` in web server config

---

## 🎯 **Decision Tree: Which Approach?**

```
Do you have web UI?
├─ YES
│  └─ Can you add credentials to server?
│     ├─ YES → Use Web App pattern
│     └─ NO  → Use Library pattern (users provide keys)
├─ NO
│  └─ Do you need to work offline?
│     ├─ YES → Use Mock Demo
│     └─ NO  → Use Library pattern
```

---

## 💡 **Key Takeaway**

| Component | Web App | Library |
|-----------|---------|---------|
| **Authentication** | Server credentials (hardcoded) | User credentials (env var) |
| **Who manages credentials** | DevOps/Admin | End user |
| **User provides API key** | ❌ No | ✅ Yes |
| **Can work offline** | ❌ No | ⚠️ Only with mock |
| **Complexity** | 🟠 Medium | 🟢 Simple |
| **Best for** | Web UI, shared service | CLI, scripts, automation |

**The web app DIDN'T need an API key because it had hardcoded credentials.**
**The library NEEDS an API key because users run it locally.**

