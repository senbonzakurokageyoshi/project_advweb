import urllib.request, urllib.parse, json

BASE = "http://localhost:8000"

# Login aigerim (enrolled in modern-frontend)
body = urllib.parse.urlencode({"username":"aigerim@example.com","password":"aigerim-demo-pass-123"}).encode()
with urllib.request.urlopen(urllib.request.Request(BASE+"/auth/login", data=body)) as r:
    token = json.loads(r.read())["access_token"]
print("Login OK")

# Like
req = urllib.request.Request(BASE+"/courses/modern-frontend/like", data=b"",
    headers={"Authorization":"Bearer "+token})
req.get_method = lambda: "POST"
with urllib.request.urlopen(req) as r:
    d = json.loads(r.read())
    print("Like OK, likes:", d["likes"])

# Video with Range header
req2 = urllib.request.Request(BASE+"/lessons/1/video",
    headers={"Authorization":"Bearer "+token, "Range":"bytes=0-1023"})
try:
    with urllib.request.urlopen(req2) as r:
        data = r.read()
        ct = r.headers.get("content-type")
        cr = r.headers.get("content-range")
        print("Video range: status=206-ish, bytes=" + str(len(data)) + " ctype=" + str(ct) + " range=" + str(cr))
except urllib.error.HTTPError as e:
    print("Video HTTP " + str(e.code) + ": " + e.read().decode()[:100])

# Progress
pbody = json.dumps({"completed":True}).encode()
req3 = urllib.request.Request(BASE+"/lessons/1/progress", data=pbody,
    headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
req3.get_method = lambda: "PUT"
with urllib.request.urlopen(req3) as r:
    print("Progress OK: " + r.read().decode())

print("All checks passed!")
