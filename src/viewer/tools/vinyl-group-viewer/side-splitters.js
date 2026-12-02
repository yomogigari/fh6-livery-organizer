// 右の列の 3 つの欄（情報・図形の内訳などの追加の欄・層）の境を、つまんで上下に動かせるようにする。
// 仕切り（.vg-splitter）の data-resize に、すぐ上の欄の id を書く。大きさはこの PC の localStorage に覚える。
// 大きくできるのは、一番下の層の欄が LAYERS_MIN だけ残る所まで。窓が小さくなったときは、見た目だけ縮める（覚えた値は変えない）。
// ダブルクリックで元の大きさ（中身に合わせる）に戻す。キーボードでは ↑ / ↓ で 20px ずつ動かす。

const STORAGE_KEY = 'lo4-vinyl-group-side-sizes-v1';
const MIN_HEIGHT = 40;
const LAYERS_MIN = 60;
const KEY_STEP = 20;

function loadSizes() {
  try {
    const value = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || '{}');
    return value && typeof value === 'object' ? value : {};
  } catch {
    return {};
  }
}

function saveSizes(sizes) {
  try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(sizes)); } catch { /* 覚えられなくても動きは同じ */ }
}

function applyHeight(element, height) {
  if (height > 0) {
    element.style.flex = `0 0 ${Math.round(height)}px`;
    element.style.maxHeight = 'none';
  } else {
    element.style.flex = '';
    element.style.maxHeight = '';
  }
}

function layersRoom() {
  const layers = document.getElementById('vg-layers');
  return layers ? layers.getBoundingClientRect().height - LAYERS_MIN : 0;
}

export function installSideSplitters(root = document) {
  const sizes = loadSizes();
  const targets = [];

  // 覚えた大きさを当て、層の欄が足りなければ、見た目だけ下の欄から順に縮める
  const fit = () => {
    targets.forEach(target => {
      const saved = Number(sizes[target.id]);
      applyHeight(target, saved > 0 ? saved : 0);
    });
    for (const target of [...targets].reverse()) {
      const short = -layersRoom();
      if (short <= 0) break;
      if (!(Number(sizes[target.id]) > 0)) continue;
      const now = target.getBoundingClientRect().height;
      applyHeight(target, Math.max(MIN_HEIGHT, now - short));
    }
  };

  root.querySelectorAll('.vg-splitter').forEach(splitter => {
    const target = document.getElementById(splitter.dataset.resize || '');
    if (!target) return;
    targets.push(target);

    const resizeBy = (startHeight, delta, room) => {
      const height = Math.max(MIN_HEIGHT, Math.min(startHeight + Math.max(0, room), startHeight + delta));
      applyHeight(target, height);
      sizes[target.id] = Math.round(height);
    };

    splitter.addEventListener('pointerdown', event => {
      if (event.button !== 0) return;
      event.preventDefault();
      const startY = event.clientY;
      const startHeight = target.getBoundingClientRect().height;
      const room = layersRoom();
      try { splitter.setPointerCapture(event.pointerId); } catch { /* 捕まえられなくても動かせる */ }
      splitter.classList.add('dragging');
      const move = moveEvent => resizeBy(startHeight, moveEvent.clientY - startY, room);
      const end = () => {
        splitter.classList.remove('dragging');
        splitter.removeEventListener('pointermove', move);
        splitter.removeEventListener('pointerup', end);
        splitter.removeEventListener('pointercancel', end);
        saveSizes(sizes);
      };
      splitter.addEventListener('pointermove', move);
      splitter.addEventListener('pointerup', end);
      splitter.addEventListener('pointercancel', end);
    });

    splitter.addEventListener('dblclick', () => {
      delete sizes[target.id];
      saveSizes(sizes);
      fit();
    });

    splitter.addEventListener('keydown', event => {
      if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
      event.preventDefault();
      event.stopPropagation();
      resizeBy(target.getBoundingClientRect().height, event.key === 'ArrowDown' ? KEY_STEP : -KEY_STEP, layersRoom());
      saveSizes(sizes);
    });
  });

  fit();
  window.addEventListener('resize', fit);
}

installSideSplitters();
