import urllib.request, urllib.parse, json

body = urllib.parse.urlencode({'username': 'aigerim@example.com', 'password': 'aigerim-demo-pass-123'}).encode()
req = urllib.request.Request('http://localhost:8000/auth/login', data=body)
with urllib.request.urlopen(req) as r:
    token = json.loads(r.read())['access_token']

# Full query matching my-courses page
query1 = {"query": """
query MyCourses($id: ID!) {
  student(id: $id) {
    name
    enrollments {
      id
      enrolledAt
      course {
        id
        title
        credits
        level
        isElective
        lessonsCount
        durationSeconds
      }
      progress {
        completedLessons
        totalLessons
        percent
        nextLessonId
      }
    }
  }
}
""", "variables": {"id": "1"}}

req2 = urllib.request.Request(
    'http://localhost:8000/graphql',
    data=json.dumps(query1).encode(),
    headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token}
)
try:
    with urllib.request.urlopen(req2) as r:
        print(json.dumps(json.loads(r.read()), indent=2)[:1000])
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read().decode()[:500])
