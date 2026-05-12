import requests

# =======
# Configuration
# =======

TENANT = "your-tenant-id"

SOURCE1_URL = "https://source1.example.com/api/data"
SOURCE2_URL = "https://source2.example.com/api/data"

CLIENT_ID = "your-client-id"
CLIENT_SECRET = "your-client-secret"

# =======
# Authentication
# =======

def get_access_token():
    url = f"https://{TENANT}.auth0.com/oauth/token"
    headers = {
        "Content-Type": "application/json"
    }
    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "client_credentials"
    }
    response = requests.post(url, headers=headers, json=data)
    return response.json().get("access_token")

# =======
# LOAD DAta From Sources
# =======

def load_source(url):
    response = requests.get(url, headers={"Authorization": f"Bearer {get_access_token()}"})
    response.raise_for_status()
    return response.json()

# =======
# Manager comparrison and transformation
# =======

def resolve_manager(manager1, manager2):
    if manager1 and manager2:
        return manager1 if manager1["last_updated"] != manager2["last_updated"] else manager1 or manager2
    return manager1 or manager2

def merge_users(users1, users2):
    return {
        "username": users1["username"],
        "email": users1.get("email") or users2.get("email"),
        "department": users1.get("department") or users2.get("department"),
        "manager" : resolve_manager(
            users1.get("manager"),
            users2.get("manager")   
        ),
        "oldmanager": users2.get("manager")
    }

# =======
# Decision Engine
# =======

def needs_approval(user):
    return user.get("oldmanager") != user["manager"]

# =======
# Approval Workflow
# =======

def build_approval(user):
    return {
        "name": "Manager Change Approval",
        "identity": user["username"],
        "stages": [
            {
                "type": "GOVERNANCE-GROUP",
                "group": "Manager Change Approvers"
            },
            {
                "type": "SOURCE_OWENER",
                "source": "Source 1"
            }
        ],
        "data": {
            "old_manager": user.get("oldmanager"),
            "new_manager": user["manager"]
        }
    }

# =======
# Update SailPoint
# =======

def update_identity(token, identity_id, data):
    url = f"https://{TENANT}.sailpoint.com/api/identities/{identity_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    payload = {
        "attributes": data
    }
    response = requests.put(url, headers=headers, json=payload)
    return response.status_code, response.text

# =======
# APPROVAL TRIGGER
# =======

def create_approval(token, approval_data):
    url = f"https://{TENANT}.sailpoint.com/api/approvals"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    response = requests.post(url, headers=headers, json=approval_data)
    return response.status_code, response.text

# =======
# Matching Logic
# =======

def match_users(source1_users, source2_users):
    
    map2 = {u["username"]: u for u in source2_users}

    merged = []
    for user1 in source1_users:
        user2 = map2.get(user1["username"])
        if user2:
            merged.append(merge_users(user1, user2))
        else:
            merged.append(user1)
    return merged

# =======
# Main Flow
# =======

def main():
    print("starting Fusion Connector...")
    token = get_access_token()
    print("Access token obtained.")

    source1 = load_source(SOURCE1_URL)
    print(f"Loaded {len(source1)} users from Source 1.")
    source2 = load_source(SOURCE2_URL)
    print(f"Loaded {len(source2)} users from Source 2.")

    merged_users = match_users(source1, source2)
    print(f"Merged {len(merged_users)} users.")

    # =======
    # Decision and Approval
    # =======

    for user in merged_users:
        if needs_approval(user):
            print(f"User {user['username']} requires approval for manager change.")
            approval_payload = build_approval(user)
            status, response = create_approval(token, approval_payload)
            print(f"Approval request for {user['username']}: {status} - {response}")
        else:
            
            status, response = update_identity(token, user["username"], user)
            print(f"Updated {user['username']}: {status} - {response}")
if __name__ == "__main__":
    main()

