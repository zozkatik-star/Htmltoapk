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

// Load AI-generated images (transparent PNGs) from assets/images/
const playerImg = new Image();
let playerLoaded = false;
playerImg.onload = () => { playerLoaded = true; };
playerImg.src = 'assets/images/character.png';

const trainImg = new Image();
let trainLoaded = false;
trainImg.onload = () => { trainLoaded = true; };
trainImg.src = 'assets/images/train.png';

const coinImg = new Image();
let coinLoaded = false;
coinImg.onload = () => { coinLoaded = true; };
coinImg.src = 'assets/images/coin.png';

// 3D Perspective projection settings
const W = canvas.width;
const H = canvas.height;
const HORIZON_Y = 210;
const VANISH_X = W / 2;
const LANE_SPACING = 155;

let gameRunning = false;
let animationId = null;
let score = 0;
let coins = 0;
let speed = 0.012;
let worldOffset = 0;
let frameCount = 0;

// Player state with smooth lane & running animation
const player = {
  lane: 0,       // -1 (left), 0 (center), 1 (right)
  visualLane: 0,
  tilt: 0,
  z: 0.92,
  jumping: false,
  jumpVel: 0,
  jumpHeight: 0
};

let obstacles = [];
let coinItems = [];

function project(laneOffset, z, heightOffset = 0) {
  const p = 0.14 + Math.pow(z, 1.55) * 0.86;
  const x = VANISH_X + laneOffset * LANE_SPACING * p;
  const y = HORIZON_Y + (H - HORIZON_Y) * p - heightOffset * p;
  return { x, y, scale: p };
}

function resetGame() {
  score = 0;
  coins = 0;
  speed = 0.012;
  worldOffset = 0;
  frameCount = 0;
  player.lane = 0;
  player.visualLane = 0;
  player.tilt = 0;
  player.jumping = false;
  player.jumpVel = 0;
  player.jumpHeight = 0;
  obstacles = [];
  coinItems = [];
  scoreEl.textContent = score;
  coinsEl.textContent = coins;
}

function moveLeft() {
  if (!gameRunning) return;
  if (player.lane > -1) {
    player.lane--;
    player.tilt = -0.22;
  }
}

function moveRight() {
  if (!gameRunning) return;
  if (player.lane < 1) {
    player.lane++;
    player.tilt = 0.22;
  }
}

function jump() {
  if (!gameRunning || player.jumping) return;
  player.jumping = true;
  player.jumpVel = 15.5;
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
    if (dx > 28) moveRight();
    else if (dx < -28) moveLeft();
  } else if (dy < -28) {
    jump();
  }
}, { passive: true });

function draw3DEnvironment() {
  const skyGrad = ctx.createLinearGradient(0, 0, 0, HORIZON_Y);
  skyGrad.addColorStop(0, '#1e3a8a');
  skyGrad.addColorStop(0.55, '#db2777');
  skyGrad.addColorStop(1, '#fb923c');
  ctx.fillStyle = skyGrad;
  ctx.fillRect(0, 0, W, HORIZON_Y);

  ctx.fillStyle = 'rgba(254, 240, 138, 0.85)';
  ctx.beginPath();
  ctx.arc(VANISH_X, HORIZON_Y - 12, 42, 0, Math.PI * 2);
  ctx.fill();

  const groundGrad = ctx.createLinearGradient(0, HORIZON_Y, 0, H);
  groundGrad.addColorStop(0, '#334155');
  groundGrad.addColorStop(1, '#0f172a');
  ctx.fillStyle = groundGrad;
  ctx.fillRect(0, HORIZON_Y, W, H - HORIZON_Y);

  ctx.fillStyle = '#475569';
  ctx.beginPath();
  ctx.moveTo(0, 80);
  ctx.lineTo(VANISH_X - 45, HORIZON_Y);
  ctx.lineTo(VANISH_X - 45, HORIZON_Y + 8);
  ctx.lineTo(0, H);
  ctx.closePath();
  ctx.fill();

  ctx.beginPath();
  ctx.moveTo(W, 80);
  ctx.lineTo(VANISH_X + 45, HORIZON_Y);
  ctx.lineTo(VANISH_X + 45, HORIZON_Y + 8);
  ctx.lineTo(W, H);
  ctx.closePath();
  ctx.fill();

  const tl = project(-1.55, 0);
  const tr = project(1.55, 0);
  const bl = project(-1.55, 1.05);
  const br = project(1.55, 1.05);
  ctx.fillStyle = '#1e293b';
  ctx.beginPath();
  ctx.moveTo(tl.x, tl.y);
  ctx.lineTo(tr.x, tr.y);
  ctx.lineTo(br.x, br.y);
  ctx.lineTo(bl.x, bl.y);
  ctx.closePath();
  ctx.fill();

  const numSleepers = 14;
  ctx.strokeStyle = '#78350f';
  for (let i = 0; i < numSleepers; i++) {
    let z = ((i / numSleepers) + worldOffset) % 1;
    const p1 = project(-1.45, z);
    const p2 = project(1.45, z);
    ctx.lineWidth = Math.max(2, 10 * p1.scale);
    ctx.beginPath();
    ctx.moveTo(p1.x, p1.y);
    ctx.lineTo(p2.x, p2.y);
    ctx.stroke();
  }

  ctx.strokeStyle = '#cbd5e1';
  [-1, 0, 1].forEach(lane => {
    [-0.36, 0.36].forEach(railOff => {
      const top = project(lane + railOff, 0);
      const bot = project(lane + railOff, 1.05);
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(top.x, top.y);
      ctx.lineTo(bot.x, bot.y);
      ctx.stroke();
    });
  });

  ctx.strokeStyle = 'rgba(251, 191, 36, 0.35)';
  ctx.lineWidth = 2;
  [-0.5, 0.5].forEach(div => {
    const top = project(div, 0);
    const bot = project(div, 1.05);
    ctx.beginPath();
    ctx.moveTo(top.x, top.y);
    ctx.lineTo(bot.x, bot.y);
    ctx.stroke();
  });
}

function spawnObjects() {
  if (frameCount % 62 === 0) {
    const lane = Math.floor(Math.random() * 3) - 1;
    obstacles.push({
      lane,
      z: 0.01,
      type: 'train'
    });
  }

  if (frameCount % 38 === 0) {
    const lane = Math.floor(Math.random() * 3) - 1;
    for (let i = 0; i < 3; i++) {
      coinItems.push({
        lane,
        z: 0.01 - i * 0.055,
        collected: false
      });
    }
  }
}

function drawCoin(c) {
  if (c.z < 0 || c.z > 1.05 || c.collected) return;
  const pos = project(c.lane, c.z, 36);
  const size = Math.max(10, 44 * pos.scale);
  const spin = Math.cos(frameCount * 0.14 + c.z * 10);

  ctx.save();
  ctx.translate(pos.x, pos.y);
  ctx.scale(Math.max(0.25, Math.abs(spin)), 1);

  if (coinLoaded) {
    ctx.drawImage(coinImg, -size / 2, -size / 2, size, size);
  } else {
    ctx.fillStyle = '#fbbf24';
    ctx.beginPath();
    ctx.arc(0, 0, size / 2, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = '#d97706';
    ctx.lineWidth = Math.max(1.5, 4 * pos.scale);
    ctx.stroke();
  }
  ctx.restore();
}

function drawTrain(ob) {
  const pos = project(ob.lane, ob.z, 0);
  const w = Math.max(24, 145 * pos.scale);
  const h = Math.max(26, 170 * pos.scale);

  ctx.fillStyle = 'rgba(0, 0, 0, 0.45)';
  ctx.beginPath();
  ctx.ellipse(pos.x, pos.y + 4, w * 0.52, h * 0.09, 0, 0, Math.PI * 2);
  ctx.fill();

  if (trainLoaded) {
    ctx.drawImage(trainImg, pos.x - w / 2, pos.y - h, w, h);
  } else {
    ctx.fillStyle = '#2563eb';
    ctx.fillRect(pos.x - w / 2, pos.y - h, w, h);
    ctx.fillStyle = '#1e3a8a';
    ctx.fillRect(pos.x - w * 0.4, pos.y - h * 0.85, w * 0.8, h * 0.4);
    ctx.fillStyle = '#fef08a';
    ctx.fillRect(pos.x - w * 0.35, pos.y - h * 0.25, w * 0.18, h * 0.12);
    ctx.fillRect(pos.x + w * 0.17, pos.y - h * 0.25, w * 0.18, h * 0.12);
  }
}

function drawPlayer() {
  player.visualLane += (player.lane - player.visualLane) * 0.22;
  player.tilt *= 0.84;

  if (player.jumping) {
    player.jumpHeight += player.jumpVel;
    player.jumpVel -= 0.9;
    if (player.jumpHeight <= 0) {
      player.jumpHeight = 0;
      player.jumping = false;
    }
  }

  const runCycle = frameCount * 0.28;
  const bob = player.jumping ? 0 : Math.abs(Math.sin(runCycle)) * 11;
  const sway = player.jumping ? 0 : Math.sin(runCycle) * 0.06;
  const stretchY = player.jumping ? 1.07 : 1 + Math.sin(runCycle * 2) * 0.035;
  const squashX = player.jumping ? 0.94 : 1 - Math.sin(runCycle * 2) * 0.03;

  const groundPos = project(player.visualLane, player.z, 0);
  const drawPos = project(player.visualLane, player.z, player.jumpHeight + bob);
  const w = 128;
  const h = 152;

  const shadowScale = Math.max(0.45, 1 - player.jumpHeight / 180);
  ctx.fillStyle = 'rgba(0, 0, 0, 0.48)';
  ctx.beginPath();
  ctx.ellipse(groundPos.x, groundPos.y - 2, 42 * shadowScale, 13 * shadowScale, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.save();
  ctx.translate(drawPos.x, drawPos.y - h / 2);
  ctx.rotate(player.tilt + sway);
  ctx.scale(squashX, stretchY);

  if (playerLoaded) {
    ctx.drawImage(playerImg, -w / 2, -h / 2, w, h);
  } else {
    ctx.fillStyle = '#ef4444';
    ctx.fillRect(-26, -30, 52, 65);
    ctx.fillStyle = '#fde68a';
    ctx.beginPath();
    ctx.arc(0, -45, 22, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function updateAndRenderEntities() {
  coinItems.forEach(c => { c.z += speed; });
  obstacles.forEach(ob => { ob.z += speed; });

  coinItems.forEach(c => {
    if (!c.collected && Math.abs(c.z - player.z) < 0.08 && Math.abs(c.lane - player.visualLane) < 0.48) {
      c.collected = true;
      coins++;
      score += 10;
      coinsEl.textContent = coins;
    }
  });

  for (const ob of obstacles) {
    if (Math.abs(ob.z - player.z) < 0.065 && Math.abs(ob.lane - player.visualLane) < 0.44) {
      if (player.jumpHeight < 95) {
        endGame();
        return;
      }
    }
  }

  coinItems = coinItems.filter(c => c.z < 1.12 && !c.collected);
  obstacles = obstacles.filter(ob => ob.z < 1.12);

  const renderList = [
    ...coinItems.map(c => ({ kind: 'coin', z: c.z, data: c })),
    ...obstacles.map(ob => ({ kind: 'train', z: ob.z, data: ob })),
    { kind: 'player', z: player.z }
  ].sort((a, b) => a.z - b.z);

  for (const item of renderList) {
    if (item.kind === 'coin') drawCoin(item.data);
    else if (item.kind === 'train') drawTrain(item.data);
    else drawPlayer();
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
  worldOffset = (worldOffset + speed * 2.2) % 1;

  if (frameCount % 6 === 0) {
    score++;
    scoreEl.textContent = score;
    if (speed < 0.028) speed += 0.000015;
  }

  draw3DEnvironment();
  spawnObjects();
  updateAndRenderEntities();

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
