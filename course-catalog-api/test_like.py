import urllib.request, urllib.parse, json

BASE = "http://localhost:8000"
body = urllib.parse.urlencode({"username":"aigerim@example.com","password":"aigerim-demo-pass-123"}).encode()
with urllib.request.urlopen(urllib.request.Request(BASE+"/auth/login", data=body)) as r:
    token = json.loads(r.read())["access_token"]

def like():
    req = urllib.request.Request(BASE+"/courses/databases-postgresql/like", data=b"",
        headers={"Authorization":"Bearer "+token})
    req.get_method = lambda: "POST"
    try:
        with urllib.request.urlopen(req) as r:
            d = json.loads(r.read())
            return 200, d["likes"]
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())["title"]

code1, val1 = like()
print(f"First like:  {code1} → {val1}")

code2, val2 = like()
print(f"Second like: {code2} → {val2}")

assert code1 == 200, f"Expected 200, got {code1}"
assert code2 == 409, f"Expected 409, got {code2}"
print("✓ Double like correctly blocked")
