# Hydra API Root Cause Analysis: Why 404 Errors in Library

## 🔍 **Problem**
Library version getting 404 errors when web app version worked perfectly.

```
❌ Library: 404 Not Found for url: https://api.access.redhat.com/hydra/cases/04509288/attachments
✅ Web app: Successfully downloaded from https://access.redhat.com/hydra/rest/cases/04509288/attachments
```

---

## 🎯 **ROOT CAUSE IDENTIFIED**

### **Issue 1: Wrong Base URL**

**Web App (CORRECT):**
```python
BASE_URL = "https://access.redhat.com/hydra/rest/cases"
```

**Library (INCORRECT):**
```python
self.api_url = "https://api.access.redhat.com/hydra"
# Results in: https://api.access.redhat.com/hydra/cases/{id}/attachments
```

**Problem:** `api.access.redhat.com` is WRONG endpoint
- Should be: `access.redhat.com/hydra/rest/cases`
- Using: `api.access.redhat.com/hydra/cases` ← 404!

---

### **Issue 2: Missing /rest/ in path**

**Web App (CORRECT):**
```
/rest/cases/{case_number}/attachments
```

**Library (INCORRECT):**
```python
url = f"{self.api_url}/cases/{case_number}/attachments"
# Results in: /cases/{case_number}/attachments (no /rest/)
```

---

### **Issue 3: Wrong Download URL Base**

**Web App (CORRECT):**
```python
ATTACHMENTS_DOWNLOAD_BASE = "https://attachments.access.redhat.com/hydra/rest/cases"
```

**Library (INCORRECT):**
```python
self.attachments_url = "https://attachments.access.redhat.com/hydra"
# But still uses wrong structure
```

---

## 📋 **Complete URL Comparison**

### **Web App - Attachments List (WORKING)**
```
GET https://access.redhat.com/hydra/rest/cases/04509288/attachments
Headers: Authorization: Bearer {token}
Response: 200 OK ✅
```

### **Library - Attachments List (BROKEN)**
```
GET https://api.access.redhat.com/hydra/cases/04509288/attachments
Headers: Authorization: Bearer {token}
Response: 404 Not Found ❌
```

---

## 🔐 **OAuth2 Token Comparison**

Both implementations fetch OAuth2 tokens the SAME way (correctly):

**Web App:**
```python
def _fetch_sso_token(client_id, client_secret):
    POST https://sso.redhat.com/auth/realms/redhat-external/protocol/openid-connect/token
    Auth: Basic {base64(CLIENT_ID:CLIENT_SECRET)}
    Scope: api.customer_case_management
    ← Returns access_token ✅
```

**Library:**
```python
def _fetch_oauth_token(self):
    POST https://sso.redhat.com/auth/realms/redhat-external/protocol/openid-connect/token
    Auth: Basic {base64(CLIENT_ID:CLIENT_SECRET)}
    Scope: api.customer_case_management
    ← Returns access_token ✅
```

**✅ OAuth2 Authentication: BOTH WORKING**

---

## 📍 **Exact Differences**

| Aspect | Web App | Library | Status |
|--------|---------|---------|--------|
| **OAuth2 Token Fetch** | ✅ CORRECT | ✅ CORRECT | MATCHING |
| **Token URL** | ✅ CORRECT | ✅ CORRECT | MATCHING |
| **Base URL** | `access.redhat.com/hydra/rest/cases` | `api.access.redhat.com/hydra` | ❌ DIFFERENT |
| **/rest/ path** | ✅ Included | ❌ Missing | DIFFERENT |
| **Attachments URL** | `attachments.access.redhat.com/hydra/rest/cases` | `attachments.access.redhat.com/hydra` | ❌ PARTIAL |
| **Case Attachment Path** | `/rest/cases/{id}/attachments` | `/cases/{id}/attachments` | ❌ DIFFERENT |

---

## 🔧 **What Needs to Change**

### **Current Library Code (BROKEN):**
```python
class HydraClient:
    def __init__(self, api_url: Optional[str] = None):
        self.api_url = api_url or "https://api.access.redhat.com/hydra"  # ❌ WRONG
        self.attachments_url = "https://attachments.access.redhat.com/hydra"  # ❌ WRONG
```

### **Should Be (CORRECT):**
```python
class HydraClient:
    def __init__(self, api_url: Optional[str] = None):
        self.api_url = api_url or "https://access.redhat.com/hydra/rest/cases"  # ✅ CORRECT
        self.attachments_url = "https://attachments.access.redhat.com/hydra/rest/cases"  # ✅ CORRECT
```

### **URL Construction Issues:**

**Current (BROKEN):**
```python
def _get_case_attachments(self, case_number: str) -> list:
    url = f"{self.api_url}/cases/{case_number}/attachments"
    # Results in: https://api.access.redhat.com/hydra/cases/04509288/attachments ❌
```

**Should Be:**
```python
def _get_case_attachments(self, case_number: str) -> list:
    url = f"{self.api_url}/{case_number}/attachments"
    # Results in: https://access.redhat.com/hydra/rest/cases/04509288/attachments ✅
```

---

## 📊 **Summary Table**

```
COMPONENT                  | WEB APP                              | LIBRARY                          | ISSUE
───────────────────────────┼──────────────────────────────────────┼──────────────────────────────────┼──────────────────
OAuth2 Auth                | ✅ Correct SSO endpoint              | ✅ Correct SSO endpoint          | NONE
Token Fetch                | ✅ Works                             | ✅ Works                         | NONE
Attachments Base URL       | access.redhat.com/hydra/rest/cases   | api.access.redhat.com/hydra      | ❌ WRONG SUBDOMAIN
Download Base URL          | attachments.access.redhat.com/.../   | attachments.access.redhat.com/.. | ⚠️ INCOMPLETE
Path Structure             | /rest/cases/{id}/attachments         | /cases/{id}/attachments          | ❌ MISSING /rest/
Final URL                  | https://access.redhat.com/...✅      | https://api.access.redhat.com/..❌ | ❌ 404 ERROR
```

---

## 🎯 **Root Cause Summary**

**Three specific API endpoint mistakes:**

1. **Wrong API subdomain:** `api.access` instead of just `access`
2. **Missing /rest/ path segment:** Path should include `/rest/cases/` not just `/cases/`
3. **URL construction logic:** Appending paths incorrectly

**Why OAuth2 works but API calls don't:**
- OAuth2 URL is correct: `sso.redhat.com` (hardcoded, never changes)
- API URL is wrong: `api.access.redhat.com` (should be `access.redhat.com/hydra/rest/cases`)

**The web app got it right, the library copy got the URL structure wrong.**

---

## ✅ **What's Working**

- ✅ OAuth2 authentication (both implementations identical)
- ✅ Token fetching from Red Hat SSO
- ✅ Bearer token usage in headers
- ✅ Error handling

## ❌ **What's Broken**

- ❌ API base URL (wrong subdomain)
- ❌ API path structure (missing /rest/)
- ❌ URL construction logic

---

## 🔍 **Evidence**

### Error Log Shows:
```
Failed to get attachments for case 04509288: 
404 Client Error: Not Found for url: 
https://api.access.redhat.com/hydra/cases/04509288/attachments
                ↑ WRONG
                Should be: access.redhat.com/hydra/rest/cases/04509288/attachments
```

### Web App Works:
```
Web app successfully uses:
https://access.redhat.com/hydra/rest/cases/04509288/attachments
                ↑ CORRECT (no 'api.' subdomain)
```

---

## 🚀 **Impact**

When these 3 URL issues are fixed:
- ✅ 404 errors will disappear
- ✅ Case numbers will be found
- ✅ Attachments will be listed
- ✅ Must-gather downloads will work
- ✅ Full E2E pipeline will function

**No code logic changes needed — just API endpoint URLs.**

