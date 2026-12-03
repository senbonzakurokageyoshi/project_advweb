import httpx
BASE = "http://localhost:8000"
login = httpx.post(f"{BASE}/auth/login", data={"username": "admin@example.com", "password": "admin-demo-password"})
HEADERS = {"Authorization": f"Bearer {login.json()['access_token']}"}
r = httpx.post(BASE + "/enrollments", json={"courseId": "ai-integration", "studentId": 3}, headers=HEADERS)
print(r.status_code, r.text[:500])
r2 = httpx.post(BASE + "/enrollments", json={"courseId": "nope", "studentId": 3}, headers=HEADERS)
print(r2.status_code, r2.text[:500])
