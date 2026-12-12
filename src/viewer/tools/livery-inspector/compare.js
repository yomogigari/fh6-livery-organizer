// 2 つのペイントを並べて比べる（2026-12-05）。左右のページの視点の知らせを、もう一方へ渡すだけ。
(() => {
  const query = new URLSearchParams(location.search);
  const frames = ['left', 'right'].map(side => {
    const url = new URL(query.get(side));
    if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1') throw new Error('unsupported page');
    const frame = document.createElement('iframe');
    frame.src = url.href;
    document.body.append(frame);
    return frame;
  });
  window.addEventListener('message', event => {
    const from = frames.findIndex(frame => frame.contentWindow === event.source);
    if (from >= 0 && (event.data?.lo4fh6Camera || event.data?.lo4fh6CameraRequest)) frames[1 - from].contentWindow.postMessage(event.data, '*');
    // 片側のページで選んだホイールの大きさ（2026-12-06）：窓の Python の口でその側だけ準備し直し、返事を返す
    const request = event.data?.lo4fh6WheelSizes;
    if (from >= 0 && request && typeof request.id === 'string') {
      const reply = result => event.source.postMessage({lo4fh6WheelSizesResult: {id: request.id, result}}, '*');
      const api = window.pywebview?.api;
      if (!api?.set_wheel_sizes) {
        reply({ok: false, error: 'unavailable'});
        return;
      }
      Promise.resolve(api.set_wheel_sizes(from, String(request.value || ''))).then(reply,
        error => reply({ok: false, error: String(error?.message || error)}));
    }
  });
})();
