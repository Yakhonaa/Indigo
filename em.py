import http.client
import json

conn = http.client.HTTPSConnection("api-capital.backend-capital.com")
payload = json.dumps({
  "identifier": "karambit.max@gmail.com",
  "password": "Maxim*202010"
})
headers = {
  'X-CAP-API-KEY': '57CF90TwlRp8zCfj',
  'Content-Type': 'application/json'
}
conn.request("POST", "/api/v1/session", payload, headers)
res = conn.getresponse()
data = res.read()
print(data.decode("utf-8"))