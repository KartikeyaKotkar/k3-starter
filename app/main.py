import random
from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="k3s-starter Mouse Game")
Instrumentator().instrument(app).expose(app)

WORD_LIST = ["k3s", "docker", "python", "gopher", "linux", "rust", "cloud", "swift", "terraform", "nginx"]


@app.get("/")
def index():
    return HTMLResponse(content=GAME_HTML, status_code=200)


@app.get("/health")
def health_check():
    return {"status": "ok", "message": "Hello from k3s!"}


GAME_HTML = """
<!DOCTYPE html>
<html>
<head>
<title>Catch the Mouse!</title>
<style>
* { margin:0; padding:0; }
body { background:#1a1a2e; height:100vh; overflow:hidden; font-family:monospace; }
#game { width:100vw; height:100vh; position:relative; cursor:none; }
#score { position:fixed; top:10px; left:10px; color:#0ff; font-size:24px; z-index:10; }
#timer { position:fixed; top:10px; right:10px; color:#f00; font-size:24px; z-index:10; }
#target {
  position:absolute; width:50px; height:50px; font-size:40px;
  display:flex; align-items:center; justify-content:center;
  border-radius:50%; cursor:pointer; user-select:none;
  transition: transform 0.1s;
}
#target:hover { transform:scale(1.2); }
#gameover {
  display:none; position:fixed; top:50%; left:50%; transform:translate(-50%,-50%);
  color:#fff; font-size:48px; text-align:center; z-index:100;
  background:rgba(0,0,0,0.8); padding:40px; border-radius:20px;
}
button { font-size:20px; padding:10px 30px; margin-top:20px; cursor:pointer; }
</style>
</head>
<body>
<div id="game">
  <div id="score">Score: 0 | Hits: 0</div>
  <div id="timer">Time: 30</div>
  <div id="target"></div>
  <div id="gameover">GAME OVER<br><span style="font-size:24px">Score: <span id="final">0</span></span><button onclick="startGame()">Play Again</button></div>
</div>
<script>
const target=document.getElementById('target');
const score=document.getElementById('score');
const timer=document.getElementById('timer');
const gameover=document.getElementById('gameover');
let s=0,h=0,t=30,iv;
const mice=['🐭','🐱','🐹','🐀','🦔'];
function pos(){
  const x=Math.random()*(window.innerWidth-60);
  const y=Math.random()*(window.innerHeight-80);
  target.style.left=x+'px';
  target.style.top=y+'px';
  target.textContent=mice[Math.floor(Math.random()*mice.length)];
}
function catchMouse(){
  s+=10;h++;pos();score.textContent='Score: '+s+' | Hits: '+h;
}
function tick(){
  t--;timer.textContent='Time: '+t;
  if(t<=0){
    clearInterval(iv);
    gameover.style.display='block';
    document.getElementById('final').textContent=s;
  }
}
function startGame(){
  s=0;h=0;t=30;gameover.style.display='none';score.textContent='Score: 0 | Hits: 0';timer.textContent='Time: 30';
  pos();clearInterval(iv);iv=setInterval(tick,1000);
}
target.onclick=catchMouse;
startGame();
</script>
</body>
</html>
"""
