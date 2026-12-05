// ペイント（Livery のフォルダーか ZIP）を窓へドラッグして開く（2026-12-04）。設定画面と 3D の画面の両方で使う。
// 場所は窓の部品（WebView2）から Python へ渡す。渡らないときは、中身をここで読んで渡す。
(() => {
  const TEXT = {
    ja: {hint: 'ここにドロップ：ペイントのフォルダー・ZIP', failed: 'このペイントを開けませんでした',
      zipNoLivery: 'ペイント（C_livery）がありません', zipManyLiveries: 'ペイントが 2 つ以上入った ZIP は開けません',
      zipTooDeep: 'ペイントが 2 階層以上のフォルダーの中にあるため開けません', zipUnreadable: 'ペイントを読めませんでした'},
    en: {hint: 'Drop a paint folder or ZIP here', failed: 'This paint could not be opened',
      zipNoLivery: 'There is no paint (C_livery) here', zipManyLiveries: 'ZIP files with more than one paint cannot be opened',
      zipTooDeep: 'The paint is more than one folder deep', zipUnreadable: 'The paint could not be read'},
  };
  const NAMES = ['c_livery', 'header', 'bigthumb.webp'];
  const texts = () => TEXT[document.documentElement.lang === 'en' ? 'en' : 'ja'];

  const readFile = file => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });

  // 落とした物の中身（ZIP はそのファイル、フォルダーはペイントの 3 つのファイルだけ）を {名前: base64} で読む
  async function readContents(file, entry) {
    const files = {};
    if (!entry?.isDirectory) {
      files[file.name] = await readFile(file);
      return files;
    }
    const reader = entry.createReader();
    for (;;) {
      const found = await new Promise((resolve, reject) => reader.readEntries(resolve, reject));
      if (!found.length) return files;
      for (const item of found) {
        if (item.isFile && NAMES.includes(item.name.toLowerCase())) {
          files[item.name] = await readFile(await new Promise((resolve, reject) => item.file(resolve, reject)));
        }
      }
    }
  }

  // open(名前, 中身か null) は {ok, retry, reason} を返す。retry のときは中身を付けて呼び直す。report(文, エラーか)
  window.installLiveryDrop = ({open, report}) => {
    const hint = document.createElement('div');
    hint.style.cssText = 'position:fixed;inset:12px;z-index:2147483000;display:none;place-items:center;pointer-events:none;'
      + 'border:3px dashed #6cb6ff;border-radius:12px;background:rgba(10,20,34,.72);color:#fff;font:700 20px sans-serif';
    document.body.append(hint);
    const isFile = event => [...(event.dataTransfer?.types || [])].includes('Files');
    let hideTimer = 0;
    addEventListener('dragover', event => {
      if (!isFile(event)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'copy';
      hint.textContent = texts().hint;
      hint.style.display = 'grid';
      clearTimeout(hideTimer);
      hideTimer = setTimeout(() => { hint.style.display = 'none'; }, 300);
    });
    addEventListener('drop', async event => {
      if (!isFile(event)) return;
      event.preventDefault();
      const file = event.dataTransfer.files[0];
      if (!file) return;
      const entry = event.dataTransfer.items[0]?.webkitGetAsEntry?.();
      try {
        try { window.chrome?.webview?.postMessageWithAdditionalObjects?.('FilesDropped', event.dataTransfer.files); } catch { /* 中身で渡す */ }
        let result = await open(file.name, null);
        if (result?.retry) result = await open(file.name, await readContents(file, entry));
        if (!result?.ok) report(texts()[result?.reason] || texts().failed, true);
      } catch (error) {
        report(texts().failed + ' (' + String(error?.message || error) + ')', true);
      }
    });
  };
})();
