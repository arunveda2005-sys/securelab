from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI()

@app.get("/", response_class=HTMLResponse)
async def test_page():
    return """
<!DOCTYPE html>
<html>
<head>
    <title>Test Server</title>
</head>
<body>
    <h1>Server is working!</h1>
    <p>If you can see this, the server is running correctly.</p>
</body>
</html>
"""

@app.get("/api/test")
async def test_api():
    return {"message": "API is working!"}

if __name__ == "__main__":
    import uvicorn
    print("🧪 Starting test server...")
    print("📍 Access at: http://localhost:8002")
    uvicorn.run(app, host="0.0.0.0", port=8002)