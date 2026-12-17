const canvas = document.getElementById('gameCanvas');
const ctx = canvas.getContext('2d');

const scoreEl = document.getElementById('score');
const coinsEl = document.getElementById('coins');
const finalScoreEl = document.getElementById('final-score');
const finalCoinsEl = document.getElementById('final-coins');
const startScreen = document.getElementById('start-screen');
const gameOverScreen = document.getElementById('game-over-screen');
const startBtn = document.getElementById('start-btn');
const restartBtn = document.getElementById('restart-btn');

// Load AI-generated images placed in assets/images/
const bgImg = new Image();
let bgLoaded = false;
bgImg.onload = () => { bgLoaded = true; };
bgImg.src = 'assets/images/background.jpg';

const playerImg = new Image();
let playerLoaded = false;
playerImg.onload = () => { playerLoaded = true; };
playerImg.src = 'assets/images/character.png';

const LANES = [100, 240, 380];
let gameRunning = false;
let animationId = null;
let score = 0;
let coins = 0;
let speed = 5.5;
let frameCount = 0;

const player = {
  lane: 1,
  x: LANES[1],
  y: 580,
  width: 72,
  height: 92,
  jumping: false,
  jumpVel: 0,
  jumpOffset: 0
};

let obstacles = [];
let coinItems = [];

function resetGame() {
  score = 0;
  coins = 0;
  speed = 5.5;
  frameCount = 0;
  player.lane = 1;
  player.x = LANES[1];
  player.jumping = false;
  player.jumpVel = 0;
  player.jumpOffset = 0;
  obstacles = [];
  coinItems = [];
  scoreEl.textContent = score;
  coinsEl.textContent = coins;
}

function moveLeft() {
  if (!gameRunning) return;
  if (player.lane > 0) player.lane--;
}

function moveRight() {
  if (!gameRunning) return;
  if (player.lane < 2) player.lane++;
}

function jump() {
  if (!gameRunning || player.jumping) return;
  player.jumping = true;
  player.jumpVel = -14;
}

window.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') moveLeft();
  if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D') moveRight();
  if (e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W' || e.key === ' ') jump();
});

let touchStartX = 0;
let touchStartY = 0;
canvas.addEventListener('touchstart', (e) => {
  touchStartX = e.touches[0].clientX;
  touchStartY = e.touches[0].clientY;
}, { passive: true });

canvas.addEventListener('touchend', (e) => {
  const dx = e.changedTouches[0].clientX - touchStartX;
  const dy = e.changedTouches[0].clientY - touchStartY;
  if (Math.abs(dx) > Math.abs(dy)) {
    if (dx > 30) moveRight();
    else if (dx < -30) moveLeft();
  } else if (dy < -30) {
    jump();
  }
}, { passive: true });

function spawnObjects() {
  if (frameCount % 65 === 0) {
    const lane = Math.floor(Math.random() * 3);
    const isTrain = Math.random() > 0.45;
    obstacles.push({
      lane,
      x: LANES[lane],
      y: -120,
      width: isTrain ? 76 : 70,
      height: isTrain ? 130 : 34,
      type: isTrain ? 'train' : 'barrier'
    });
  }

  if (frameCount % 45 === 0) {
    const lane = Math.floor(Math.random() * 3);
    coinItems.push({
      lane,
      x: LANES[lane],
      y: -40,
      radius: 15
    });
  }
}

function drawBackground() {
  if (bgLoaded) {
    ctx.drawImage(bgImg, 0, 0, canvas.width, canvas.height);
    ctx.fillStyle = 'rgba(0,0,0,0.2)';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  } else {
    const grad = ctx.createLinearGradient(0, 0, 0, canvas.height);
    grad.addColorStop(0, '#312e81');
    grad.addColorStop(1, '#111827');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  }

  // Draw 3 railway lanes
  ctx.strokeStyle = 'rgba(255,255,255,0.22)';
  ctx.lineWidth = 3;
  ctx.setLineDash([22, 18]);
  ctx.lineDashOffset = -((frameCount * speed) % 40);
  [170, 310].forEach(lineX => {
    ctx.beginPath();
    ctx.moveTo(lineX, 0);
    ctx.lineTo(lineX, canvas.height);
    ctx.stroke();
  });
  ctx.setLineDash([]);
}

function drawPlayer() {
  // Smooth lane transition
  const targetX = LANES[player.lane];
  player.x += (targetX - player.x) * 0.25;

  if (player.jumping) {
    player.jumpOffset += player.jumpVel;
    player.jumpVel += 0.75;
    if (player.jumpOffset >= 0) {
      player.jumpOffset = 0;
      player.jumping = false;
    }
  }

  const drawX = player.x - player.width / 2;
  const drawY = player.y - player.height / 2 + player.jumpOffset;

  // Shadow
  ctx.fillStyle = 'rgba(0,0,0,0.35)';
  ctx.beginPath();
  ctx.ellipse(player.x, player.y + player.height / 2 - 4, 28, 10, 0, 0, Math.PI * 2);
  ctx.fill();

  if (playerLoaded) {
    ctx.drawImage(playerImg, drawX, drawY, player.width, player.height);
  } else {
    ctx.fillStyle = '#ef4444';
    ctx.fillRect(drawX + 12, drawY + 12, player.width - 24, player.height - 20);
    ctx.fillStyle = '#fde68a';
    ctx.beginPath();
    ctx.arc(player.x, drawY + 16, 16, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawObstacles() {
  obstacles.forEach((ob) => {
    ob.y += speed;
    const x = ob.x - ob.width / 2;
    const y = ob.y - ob.height / 2;

    if (ob.type === 'train') {
      ctx.fillStyle = '#3b82f6';
      ctx.fillRect(x, y, ob.width, ob.height);
      ctx.fillStyle = '#1e3a8a';
      ctx.fillRect(x + 8, y + 12, ob.width - 16, ob.height - 24);
      ctx.fillStyle = '#fef08a';
      ctx.fillRect(x + 12, y + ob.height - 26, 14, 10);
      ctx.fillRect(x + ob.width - 26, y + ob.height - 26, 14, 10);
    } else {
      ctx.fillStyle = '#f97316';
      ctx.fillRect(x, y, ob.width, ob.height);
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(x + 8, y + 6, ob.width - 16, 8);
    }
  });
  obstacles = obstacles.filter(ob => ob.y < canvas.height + 150);
}

function drawCoins() {
  coinItems.forEach((c) => {
    c.y += speed;
    ctx.fillStyle = '#fbbf24';
    ctx.beginPath();
    ctx.arc(c.x, c.y, c.radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = '#f59e0b';
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.fillStyle = '#fffbeb';
    ctx.font = 'bold 14px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('$', c.x, c.y + 1);
  });
  coinItems = coinItems.filter(c => c.y < canvas.height + 50);
}

function checkCollisions() {
  const px = player.x;
  const py = player.y + player.jumpOffset;

  // Coins
  for (let i = coinItems.length - 1; i >= 0; i--) {
    const c = coinItems[i];
    const dist = Math.hypot(px - c.x, py - c.y);
    if (dist < 42) {
      coins++;
      score += 10;
      coinsEl.textContent = coins;
      coinItems.splice(i, 1);
    }
  }

  // Obstacles
  for (const ob of obstacles) {
    const dx = Math.abs(px - ob.x);
    const dy = Math.abs(py - ob.y);
    if (dx < 36 && dy < (ob.height / 2 + 24)) {
      if (ob.type === 'barrier' && player.jumpOffset < -42) {
        continue;
      }
      endGame();
      break;
    }
  }
}

function endGame() {
  gameRunning = false;
  cancelAnimationFrame(animationId);
  finalScoreEl.textContent = score;
  finalCoinsEl.textContent = coins;
  gameOverScreen.classList.remove('hidden');
}

function loop() {
  if (!gameRunning) return;
  frameCount++;
  if (frameCount % 6 === 0) {
    score++;
    scoreEl.textContent = score;
    if (speed < 12) speed += 0.008;
  }

  drawBackground();
  spawnObjects();
  drawCoins();
  drawObstacles();
  drawPlayer();
  checkCollisions();

  animationId = requestAnimationFrame(loop);
}

function startGame() {
  resetGame();
  startScreen.classList.add('hidden');
  gameOverScreen.classList.add('hidden');
  gameRunning = true;
  loop();
}

startBtn.addEventListener('click', startGame);
restartBtn.addEventListener('click', startGame);
