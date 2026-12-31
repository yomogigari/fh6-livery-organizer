import * as THREE from 'three';
import {requireVerifiedWheelSource} from './source-wheel-identity-gate.mjs';
import {bodyKitForTitle} from './body-kit-title.js';
import {sourceNeutralMaterialRole, sourceMirrorHousingPaintStandardGate,
  sourceMirrorFactoryStandardEligible, sourceMirrorOriginalMaterialRetentionAllowed,
  sourceOriginalAccessoryStandardGate,
  sourceOriginalNonPaintTrimGuard} from './source-neutral-material-role.mjs';
import {sourceOriginalResearchLiverySides, sourceOriginalResearchMeshRole} from './source-original-livery-permission.mjs';
import {auditOriginalDxilTwoTextures, createDxilVsPsResearchMaterial, FEOW_ORIGINAL} from './source_tire_dxil_text.mjs';
import {shouldAutoApplySignedFeow} from './source_tire_feow_default.mjs';
import {sourceTireNormalCountGate} from './source-tire-normal-count-gate.mjs';
import {wheelTireInspectionRequest, wheelTireInspectionKeep, isolateFinalWheelTireScene}
  from './wheel-tire-final-scene-isolation.mjs';
import {sourceBoundWheelPaintRoute} from './wheel-material-source-router.mjs';
import {sourceWheelFinishEvidence, wheelFinishDecision} from './wheel-finish-source-gate.mjs';
import {applyCandyWheelLayer, sourceWheelPrimaryPaintStandard, sourceWheelStandardAutoEligible, sourceWheelFinishHasExactMeshRoute} from './wheel-paint-source-color.mjs';
import {validateSourceMeshFinishEvidence, sourceMeshFinishForPaintMesh, sourceFinishTrialColor}
  from './source-mesh-finish.mjs';
import {researchSourceFinishCandidate, researchSourceFinishFlakeInput} from './source-finish-pbr.mjs';
import {sourceWheelGenericPrimaryStandardRoute} from './wheel-lip-fallback.mjs';
import {summarizeWheelPaintStandardDraw} from './wheel-paint-draw-audit.mjs';
import {reconcileLoadedSourceWheelMaterials, isVerifiedSourceWheelMap, retainVerifiedSourceWheelMap, signedWheelSceneReconciled} from './source-wheel-glb-material-reconcile.mjs';
import {sourceWheelUvAttributeName} from './source-wheel-uv-channel.mjs';
import {frameBufferImage, downloadImage, withReferenceCaptureResolution, captureFilename} from './rm_capture.mjs';
import {evaluateReleaseSceneCapture} from './release-scene-capture-audit.mjs';
import {saveCaptureImage} from './native-image-save.mjs';
import {appendCaptureCaption, formatCaptureTime} from './capture-caption.mjs';
import {formatDisplayDateText} from './date-format.mjs';
import {orderStockPlates} from './plate-layers.mjs';
import {orderLampLenses} from './lamp-lens-layers.mjs';
import {composeSixCarViews, SIX_CAR_VIEWS} from './six-view-capture.mjs';
import {frameVisibleCar, horizontalOverheadCameraUp} from './camera-frame-fit.mjs';
import {DRIVER_VIEW_DIRECTIONS, DRIVER_VIEW_NEAR, driverEyePosition, driverViewFov, driverViewPartKind}
  from './driver-view.mjs';
import {THUMBNAIL_CAMERA_PRESET_ID, THUMBNAIL_CAMERA_DIRECTION, thumbnailCameraDirection}
  from './thumbnail-camera-preset.mjs';
import {OPEN_PART_FIRST_SLOT, OPEN_PART_SLOT_COUNT, fadeBlackAt, fadeDuration, normalizeOpenParts,
  openPartBinding, openPartBlockers, openPartCloseBlockers, openPartHasButton, openPartInCloseAll, openPartLabel, openPartLayersMatrix,
  openPartsClosedBy, openPartsForOpenAll, stepOpenProgress} from './open-parts.mjs';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import {inspectReceivedSourceWheelGlb} from './source-wheel-glb-browser-preflight.mjs';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { applyTranslations, getLanguage, setLanguage, t } from './i18n.js';
import { buildProductionGpuPaintAtlas, prewarmPlanWorkers } from './gpu-livery-production.js';
import { probeWebgl2Rgba8RenderTarget } from './gpu-livery-capability-probe.mjs';
import { createFirstFrameWebglProfiler, createFirstFrameRenderPassProfiler } from './webgl-first-frame-profile.js';
import {measureLosslessAtlasPng} from './gpu-atlas-png-size-probe.js';
import {measureSyntheticOpfsIo} from './gpu-atlas-synthetic-opfs-probe.js';
import {measureSparseAtlasTiles} from './gpu-atlas-sparse-tile-probe.js';
import {createDemoVehicleMosaic, normalizedDemoStrength, maskedDemoText} from './demo-privacy.js';
import {installPlainPaintMenu} from './plain-paint.mjs';
import {installOpenOrder} from './open-order.mjs';
import {installSlideshow} from './slideshow.mjs';
import {createFpsMonitor, lowerImageQualityTier, softwareRendererMatch} from './render-health.mjs';

// ---- 「HDR の見え方に寄せる」の表示の色域（2026-11-29）----
// HDR の画面に映る色へ寄せる（照明の欄の入・切。照明の組とは別で、どの照明でも使える。既定は切）。Viewer は SDR（BT.709）の色で描くので、HDR の画面では色が狭くくすんで見える。
// トーンの写し（ACES）の後の表示の線形の色（0〜1）に、BT.2020→BT.709 の行列（Three.js の LINEAR_REC2020_TO_LINEAR_SRGB と
// 同じ値）を単位行列と強さで混ぜて掛け、0〜1 に切ってから sRGB にする（709 の値を 2020 の原色の値として読み直す形で、彩度が上がる）。
// 灰の軸（R＝G＝B）は行列の各行の和が 1 なので変わらない（白・灰・黒は色づかない）。強さは Xbox の見本の画像
// （4354 の 7 角度・3960 の 4 角度）との ΔE で決めた（1.0 で 4354 は 36.1→25.9、3960 は 6.7→7.3）。
// 入・切で材質のシェーダーを作り直さないよう、全材質が共有する toneMappingExposure の符号で選ぶ
// （負なら絶対値の露出で ACES を掛けたあと色域を変える。正なら今までの ACES と同じ計算）。
// 同じ選び方を、輪郭補正の合成（lo4ACESFilmic）とデモ用保護の合成（demo-privacy.js）にも入れてある。
const LO4_XBOX_DISPLAY_GAMUT_STRENGTH = 1.0;
const LO4_XBOX_DISPLAY_GAMUT_GLSL = `
vec3 lo4XboxDisplayGamut( vec3 color ) {
  const mat3 lo4Rec2020ToRec709 = mat3(
    vec3( 1.6605, - 0.1246, - 0.0182 ),
    vec3( - 0.5876, 1.1329, - 0.1006 ),
    vec3( - 0.0728, - 0.0083, 1.1187 )
  );
  return clamp( mix( color, lo4Rec2020ToRec709 * color, ${LO4_XBOX_DISPLAY_GAMUT_STRENGTH.toFixed(4)} ), 0.0, 1.0 );
}
`;
function installXboxDisplayGamut() {
  const chunk = THREE.ShaderChunk.tonemapping_pars_fragment;
  const custom = 'vec3 CustomToneMapping( vec3 color ) { return color; }';
  if (typeof chunk !== 'string' || chunk.includes('lo4XboxDisplayGamut') || !chunk.includes(custom)
      || !chunk.includes('vec3 ACESFilmicToneMapping( vec3 color )')) {
    if (typeof chunk === 'string' && !chunk.includes('lo4XboxDisplayGamut')) {
      console.warn('LO4FH6: Three.js のトーンの写しの部品の形が違うため、Xbox風 の表示の色域は使いません。');
    }
    return false;
  }
  // ACESFilmicToneMapping は色に toneMappingExposure / 0.6 を掛けるので、露出が負のときは色の符号を返して渡す
  THREE.ShaderChunk.tonemapping_pars_fragment = chunk.replace(custom, LO4_XBOX_DISPLAY_GAMUT_GLSL
    + 'vec3 CustomToneMapping( vec3 color ) {\n'
    + '  if ( toneMappingExposure < 0.0 ) return lo4XboxDisplayGamut( ACESFilmicToneMapping( - color ) );\n'
    + '  return ACESFilmicToneMapping( color );\n}');
  return true;
}
const xboxDisplayGamutInstalled = installXboxDisplayGamut();

// ---- 部屋の箱に合わせた映り込み（スタジオ（ゲーム）、2026-12-23） ----
// 環境マップは 1 点で撮った遠景なので、そのまま引くと壁が無限に遠い物として映る（車体を動いても看板の映りが動かない）。
// 原本のスタジオは車のすぐ周りに壁がある部屋なので、映り込みの向きを部屋の箱で直す（箱の補正。立方体を撮った点から、
// 映る点が箱の壁に当たる所を見た向きで引く）。PMREM の粗さの段も同じ向きで引くので、ぼけた映り込みにも効く。
// 標準・物理の材質（MeshStandardMaterial・MeshPhysicalMaterial）の映り込みの部品だけを差し替える。lo4BoxMin.w が 0 の
// 間（スタジオ（ゲーム）以外の照明）は今までと同じ向きで引く。値は全材質で共有する（three.js は x を持つ普通の物を
// 写さずに渡すので、Vector でない物にしてある）。
const studioBoxProjection = Object.freeze({
  min: {x: 0, y: 0, z: 0, w: 0},  // 箱の小さい角（世界の座標）。w が 1 で使う
  max: {x: 0, y: 0, z: 0, w: 0},  // 箱の大きい角
  probe: {x: 0, y: 0, z: 0},  // 立方体を撮った点（世界の座標）
});
function installStudioBoxProjection() {
  const include = '#include <envmap_physical_pars_fragment>';
  const chunk = THREE.ShaderChunk.envmap_physical_pars_fragment;
  const anchor = 'reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );';
  const libraries = [THREE.ShaderLib.standard, THREE.ShaderLib.physical];
  if (typeof chunk !== 'string' || !chunk.includes(anchor)
      || libraries.some(library => !library || typeof library.fragmentShader !== 'string'
        || !library.fragmentShader.includes(include) || !library.uniforms)) {
    console.warn('LO4FH6: Three.js の映り込みの部品の形が違うため、スタジオの映り込みを部屋の箱で直しません。');
    return false;
  }
  const patched = `uniform vec4 lo4BoxMin;
uniform vec4 lo4BoxMax;
uniform vec3 lo4BoxProbe;
// 映る点（この画素の世界の位置）から向き direction に進んで箱の壁に当たる点を、立方体を撮った点から見た向き
vec3 lo4BoxProjectedDirection( const in vec3 direction ) {
  if ( lo4BoxMin.w < 0.5 ) return direction;
  vec3 world = cameraPosition + ( vec4( - vViewPosition, 0.0 ) * viewMatrix ).xyz;
  vec3 farPlanes = max( ( lo4BoxMax.xyz - world ) / direction, ( lo4BoxMin.xyz - world ) / direction );
  float distance = min( min( farPlanes.x, farPlanes.y ), farPlanes.z );
  if ( ! ( distance > 0.0 ) ) return direction;
  return normalize( world + direction * distance - lo4BoxProbe );
}
` + chunk.replace(anchor, `${anchor}\n\t\t\treflectVec = lo4BoxProjectedDirection( reflectVec );`);
  for (const library of libraries) {
    library.fragmentShader = library.fragmentShader.replace(include, patched);
    library.uniforms.lo4BoxMin = {value: studioBoxProjection.min};
    library.uniforms.lo4BoxMax = {value: studioBoxProjection.max};
    library.uniforms.lo4BoxProbe = {value: studioBoxProjection.probe};
  }
  return true;
}
const studioBoxProjectionInstalled = installStudioBoxProjection();

// ---- 車体への映り込みの入・切（2026-12-24） ----
// 切にすると、車（車体・ガラス・ホイールなど、標準・物理の材質）に周りの景色と光の筋が映らなくなり、ペイントの色と模様
// だけを見られる。全材質が共有する値 1 つ（lo4CarReflection.x。1 が入、0 が切）で選ぶので、シェーダーも材質も作り直さない。
// 切のとき：
//  (1) 環境の映り込みは、面の向きのいちばんぼけた色で引く（金属は黒くならず、一様な色の面になる）。
//  (2) 上塗りの透明な層は無い物として描く（映り込みも、斜めの面で下の色を暗くする分も掛けない）。
//  (3) 映り込みの光は、材質の金属の割合だけ残す（ペイント・樹脂・ガラスは映り込み無し）。
// 値は studioBoxProjection と同じく、写されない普通の物にして共有する。床は対象にしない（keepFloorReflection）。
const carReflectionState = {x: 1, y: 0, z: 0, w: 0};
function installCarReflectionSwitch() {
  const radiance = 'vec3 getIBLRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness ) {';
  const specular = 'vec3 totalSpecular = reflectedLight.directSpecular + reflectedLight.indirectSpecular;';
  const coat = 'outgoingLight = outgoingLight * ( 1.0 - material.clearcoat * Fcc ) + ( clearcoatSpecularDirect + clearcoatSpecularIndirect ) * material.clearcoat;';
  const anchors = [radiance, specular, coat];
  const libraries = [THREE.ShaderLib.standard, THREE.ShaderLib.physical];
  // 映り込みの部品（envmap_physical_pars_fragment）は installStudioBoxProjection が文に開いてある
  if (!studioBoxProjectionInstalled || libraries.some(library => anchors.some(anchor => !library.fragmentShader.includes(anchor)))) {
    console.warn('LO4FH6: Three.js の映り込みの部品の形が違うため、車体への映り込みの入・切は使えません。');
    return false;
  }
  for (const library of new Set(libraries)) {
    library.fragmentShader = 'uniform vec4 lo4CarReflection;\n' + library.fragmentShader
      .replace(radiance, 'vec3 getIBLRadiance( const in vec3 viewDir, const in vec3 normal, const in float sourceRoughness ) {\n'
        + '\t\tfloat roughness = mix( 1.0, sourceRoughness, lo4CarReflection.x );')
      .replace(specular, `${specular}\n\ttotalSpecular *= mix( clamp( metalnessFactor, 0.0, 1.0 ), 1.0, lo4CarReflection.x );`)
      .replace(coat, `if ( lo4CarReflection.x > 0.5 ) ${coat}`);
    library.uniforms.lo4CarReflection = {value: carReflectionState};
  }
  return true;
}
const carReflectionInstalled = installCarReflectionSwitch();
// 入・切。既定は入。URL の car-reflection（1／0）は試しの上書きで、あれば保存した値より先に使う
const carReflectionUrlParam = new URLSearchParams(window.location.search).get('car-reflection');
carReflectionState.x = carReflectionInstalled && carReflectionUrlParam === '0' ? 0 : 1;
// 「HDR の見え方に寄せる」の入・切。既定は切。Viewer の窓では保存した値（viewer_preferences.hdr_look）を最初の 1 回だけ
// 受け取る。URL の hdr-look（1／0）は試しの上書きで、あれば保存した値より先に使う。
const hdrLookUrlParam = new URLSearchParams(window.location.search).get('hdr-look');
let hdrDisplayLook = xboxDisplayGamutInstalled && hdrLookUrlParam === '1';
// 照明の露出を renderer に渡す値にする（HDR の見え方に寄せるときは負の値で知らせる）
function lo4ToneMappingExposureFor(exposure) {
  const value = Math.abs(Number(exposure) || 0);
  return xboxDisplayGamutInstalled && hdrDisplayLook ? -value : value;
}

const atlasPngProbeRequested = new URLSearchParams(window.location.search).get('atlas-capacity-probe') === 'png-lossless';
let atlasPngProbeCanvas = null;
let atlasPngProbeStarted = false;
let atlasPngProbeFinished = !atlasPngProbeRequested;

const SECTION_COUNT = 11;
const RENDER_CONTRACT_FORMAT = 'lo4fh6_section_render_contract_v3';
const ALL_BODY_SIDES = 0x1f;
const ALL_GLASS_SIDES = 0x7c0;
const SLOT_GEOMETRY_SIDES = [0, 1, 2, 4, 3, 5, 6, 7, 8, 10, 9];
const canvas = document.querySelector('#canvas');
const viewport = document.querySelector('#viewport');
const status = document.querySelector('#status');
const renderErrorWarning = document.querySelector('#lo4fh6-render-error-warning');
const recoverableShaderContinueToggle = document.querySelector('#recoverable-shader-error-continue');
const gpuPaintInfo = document.querySelector('#gpu-paint-info');
const title = document.querySelector('#title');
const demoHideTitle = document.querySelector('#demo-hide-title');
const demoHideSource = document.querySelector('#demo-hide-source');
const demoMosaicBody = document.querySelector('#demo-mosaic-body');
const demoMosaicStrength = document.querySelector('#demo-mosaic-strength');

const vehicle = document.querySelector('#vehicle');
const assemblyInfo = document.querySelector('#assembly-info');
const renderInfo = document.querySelector('#render-info');
const compareInfo = document.querySelector('#compare-info');
const finishInfo = document.querySelector('#finish-info');
const layerInfo = document.querySelector('#layer-info');
const resetButton = document.querySelector('#reset');
const rotateButton = document.querySelector('#rotate');
const lightsButton = document.querySelector('#lights');
const captureJpegButton = document.querySelector('#rm-capture-jpeg');
const capturePngButton = document.querySelector('#rm-capture-png');
const sixViewsJpegButton = document.querySelector('#rm-six-views-jpeg');
const sixViewsPngButton = document.querySelector('#rm-six-views-png');
let rmCaptureFormat = null;
let rmCaptureBusy = false;
const wheelsCheckbox = document.querySelector('#wheels');
// 画質（2026-11-28）：以前の「表示プリセット」「描画品質」「輪郭補正」を 1 つにまとめた欄
const imageQualitySelect = document.querySelector('#image-quality');
// 研究・診断用の欄（と描画情報・診断）の表示の入・切（設定 viewer_show_research_menu。既定は切）
const showResearchMenuCheckbox = document.querySelector('#show-research-menu');
const researchOnlyElements = [...document.querySelectorAll('.lo4fh6-research-only')];
const materialModeSelect = document.querySelector('#material-mode');
const compareModeSelect = document.querySelector('#compare-mode');
const compareSplitControl = document.querySelector('#compare-split-control');
const compareSplitInput = document.querySelector('#compare-split');
const compareSplitOutput = document.querySelector('#compare-split-output');
const differenceGainControl = document.querySelector('#difference-gain-control');
const differenceGainInput = document.querySelector('#difference-gain');
const differenceGainOutput = document.querySelector('#difference-gain-output');
const glassModeSelect = document.querySelector('#glass-mode');
const environmentModeSelect = document.querySelector('#environment-mode');
// 照明の欄の「HDR の見え方に寄せる」（設定 viewer_hdr_look。既定は切）
const hdrLookCheckbox = document.querySelector('#hdr-look');
// 照明の欄の「床に車を映す」：切（off）／止まっているとき（still。既定）／常に（always）。設定 viewer_studio_floor_mirror
// （2026-12-23 に入・切で足し、2026-12-24 に 3 つから選ぶ形にした）
const studioFloorMirrorSelect = document.querySelector('#studio-floor-mirror');
// 照明の欄の「照明の色」（設定 viewer_light_color。既定は標準。2026-12-09）
const lightColorSelect = document.querySelector('#light-color');
// 照明の欄の「ガレージの壁を表示」（設定 viewer_garage_walls。既定は切）と「車体をひっくり返す」（覚えない。2026-12-07）
const garageWallsCheckbox = document.querySelector('#garage-walls');
// 照明の欄の「車体への映り込み」（設定 viewer_car_reflection。既定は入）
const carReflectionCheckbox = document.querySelector('#car-reflection');
const flipVehicleCheckbox = document.querySelector('#flip-vehicle');
const reflectionAngleControl = document.querySelector('#reflection-angle-control');
const reflectionAngleInput = document.querySelector('#reflection-angle');
const reflectionAngleOutput = document.querySelector('#reflection-angle-output');
const reflectionStrengthControl = document.querySelector('#reflection-strength-control');
const reflectionStrengthInput = document.querySelector('#reflection-strength');
const reflectionStrengthOutput = document.querySelector('#reflection-strength-output');
const aaModeSelect = document.querySelector('#aa-mode');
const rotateSpeedSelect = document.querySelector('#rotate-speed');
const languageSelect = document.querySelector('#language');
const bodyKitControl = document.querySelector('#body-kit-control');
const bodyKitSelect = document.querySelector('#body-kit');
const partOptionControls = document.querySelector('#part-option-controls');
const wheelSizeControls = document.querySelector('#wheel-size-controls');
const wheelSizeNote = document.querySelector('#wheel-size-note');
const bodyPartsEmptyNotice = document.querySelector('#body-parts-empty');
// 開く部品の開け閉め（2026-12-07）
const openPartsControls = document.querySelector('#open-parts-controls');
const openPartsList = document.querySelector('#open-parts-list');
const openPartsNote = document.querySelector('#open-parts-note');
const openPartsOpenAllButton = document.querySelector('#open-parts-open-all');
const openPartsCloseAllButton = document.querySelector('#open-parts-close-all');
const openPartsFadeLayer = document.querySelector('#open-parts-fade');
const sectionFilterSelect = document.querySelector('#section-filter');
const viewButtons = [...document.querySelectorAll('[data-view]')];
const viewerParams = new URLSearchParams(window.location.search);
// 2 つのペイントを並べて比べる窓（compare.html）の片側として開いたか（2026-12-05）
const sideBySide = viewerParams.get('side-by-side') === '1' && window.parent !== window;
document.body.classList.toggle('side-by-side', sideBySide);
// 開いてから車の最初の 1 枚を描くまで、描画の画面を出さない（車の無いスタジオの壁や床だけが先に見えていた。2026-12-25）
viewport.classList.add('first-view-pending');
// 開発用撮影時のみ同一Viewer完成材質処理後のWheel/Tireへ可視対象を制限。
const wheelTireInspectionScope = wheelTireInspectionRequest(viewerParams);
// 明示した研究受入URLだけで4K実フレームと原本Wheel全提出を評価。通常保存は不変。
const releaseSceneCaptureAuditRequested = viewerParams.get('release-scene-capture-audit') === '1';
const releaseRequireGlass = viewerParams.get('release-scene-require-glass') === '1';
let gpuOnlyPaintCompleted = false;
// 元GLB SHAとCarbin→YRVL材質Hashを検証して標準CarPaintへ色を接続。
let sourceMeshFinishVerifiedGroups = null;
// Windows受入済みの原本材質と追加Grade中立化は単一の標準処理。
// Gitブランチが唯一の機能隔離境界であり、URLによるOFF/研究分岐を置かない。
const sourceNeutralResearch = true;
const sourceLiveryNeutralResearch = true;
// 旧r485 FrontSide比較。透明ガラス二重描画の仮説をA/Bする研究URLだけ有効。
// 原本二画像・ModelBin/MatI署名が揃ったタイヤに限り自動適用。利用者ON/OFFは不要。
const sourceTireDxilProvenanceMode = 'signed-original-material-auto';
// ビルド識別はURLのリビジョン推測に頼らず実ソースに固定する。
// 研究ON指定と、sidewall 4輪への実際の材質割当は区別して画面へ記録。
// 署名済みHTMLの代替値を表示用Build識別情報の単一正本とする。
// 以前のviewer.jsは新0659版HTMLの識別値を旧2352へ上書きしていた。
// 表示用Build文字列と診断APIの内容を一致させる。
const lo4fh6BuildLabel = document.querySelector('#lo4fh6-build-label');
const visibleBuildLabel = lo4fh6BuildLabel?.textContent?.trim() || t('build.unspecified');
const lo4fh6BuildId = {
  revision:'rM054442', baseBuild:'FEOW-DXIL 20261106-2006-JST',
  buildLabel:visibleBuildLabel,
  researchRequested:false,
  sidewallMaterialsApplied:0,
  xboxApproved:false,
};
window.__lo4fh6BuildId = lo4fh6BuildId;
const lo4fh6ModeLabel = document.querySelector('#lo4fh6-mode-label');
// 描画モードの札の状態（null＝自動判定の前。言語を変えたときに同じ状態で書き直す）
let lo4fh6ModeLabelSidewall = null;
updateModeLabel();
// 版の札：index.html が読んだ版の記録から、今の言語の文を組み立てる（index.html の後でも先でも同じに出す）
window.__lo4fh6FormatBuildLabel = formatBuildIdentityLabel;
refreshBuildLabel();

// 版の記録（index.html が読んだ物）から、今の言語の版の文を作る。記録の display_label は日本語の文なので、
// 日本語のときは配布の記録の文をそのまま使い、ほかは番号・ブランチ・日付から組み立てる（2026-11-29）。
function formatBuildIdentityLabel(identity, fallbackLabel = '') {
  const ja = getLanguage() === 'ja';
  if (!identity || typeof identity !== 'object') {
    return fallbackLabel === undefined || fallbackLabel === null ? t('build.pending') : t('build.unidentified');
  }
  const commit = /^[0-9a-f]{40}$/.test(identity.source_commit || '') ? identity.source_commit.slice(0, 12) : '';
  if (identity.schema === 'lo4fh6.viewer.runtime-source-identity.v1' && commit) {
    if (identity.source_type === 'git-archive') {
      const date = /^\d{4}-\d{2}-\d{2}$/.test(identity.source_committed_date || '')
        ? formatDisplayDateText(identity.source_committed_date, getLanguage()) : '';
      return date ? t('build.source_dated', {commit, date}) : t('build.source', {commit});
    }
    // ブランチの名前はサーバーが安全な文字だけにしている。
    return t('build.git_checkout', {commit, branch: String(identity.source_branch || 'detached-HEAD')});
  }
  if (identity.schema === 'lo4fh6.viewer.private-build-identity.v1') {
    if (ja && typeof identity.display_label === 'string' && identity.display_label) return identity.display_label;
    if (!commit) return t('build.private_kit_unknown');
    return t('build.private_kit', {commit,
      built: formatDisplayDateText(String(identity.built_at_jst || identity.source_commit_at_jst || '-'), getLanguage())});
  }
  return ja && fallbackLabel ? fallbackLabel : t('build.unidentified');
}

// 版の札を今の言語で書き直す。index.html の記録がまだ無いときは「確認中」。
function refreshBuildLabel() {
  if (!lo4fh6BuildLabel) return;
  const state = window.__lo4fh6BuildIdentity;
  const label = state ? formatBuildIdentityLabel(state.identity, state.fallbackLabel) : t('build.pending');
  lo4fh6BuildLabel.textContent = label;
  lo4fh6BuildId.buildLabel = label;
}

// 描画モードの札を今の言語で書く（側面文字を自動で付けた後は、付けた数を出す）
function updateModeLabel() {
  if (!lo4fh6ModeLabel) return;
  lo4fh6ModeLabel.textContent = lo4fh6ModeLabelSidewall
    ? t('mode.tire_applied', lo4fh6ModeLabelSidewall)
    : t('mode.tire_auto');
}

// 原本Wheel仕上げ・Mirror/Accessoryは元SHA/MatIなどで標準自動判定する。
// 追加ランタイム研究URLによる未承認材質の切替は置かない。
const ASSET_ROUTING_MODES = ['asset_routing', 'asset_routing_r175_baseline', 'carbon_detail_uv0_probe', 'carbon_detail_uv1_probe', 'carbon_detail_texture_uv0_probe', 'carbon_detail_texture_uv1_probe', 'carbon_mask_texture_uv0_probe', 'carbon_mask_texture_uv1_probe', 'asset_routing_roughness', 'asset_routing_roughness_032', 'asset_routing_roughness_036', 'asset_routing_clearcoat', 'asset_routing_ibl'];
const MATERIAL_MODES = ['physical', ...ASSET_ROUTING_MODES, 'base_paint_direct', 'base_paint_mask', 'reflection_only', 'reflection_boost', 'basic', 'diagnostic', 'decal_alpha', 'decal_luma'];
// 画質の段（2026-11-28）。段の名前は設定 preview-settings.json の quality_preset と同じ（以前の描画品質の名前は
// renderQuality。ウルトラだけ reference）。段ごとに、準備の品質（q1〜q4）・描画面の倍率の上限（qualityProfile）・
// 輪郭補正の組が決まる。組は以前の表示プリセット（高速・標準・高画質・ウルトラ）の組のまま。
// 軽量（以前の「高速」・描画品質の「最低」）は、グラフィックスのメモリーが少ない PC と Full HD の画面のために残す。
const IMAGE_QUALITY_TIERS = {
  minimum: {renderQuality: 'minimum', aaMode: 'off'},
  standard: {renderQuality: 'standard', aaMode: 'soft'},
  high: {renderQuality: 'high', aaMode: 'standard'},
  ultra: {renderQuality: 'reference', aaMode: 'strong'},
};
function imageQualityTierFor(quality) {
  return Object.keys(IMAGE_QUALITY_TIERS).find(name => IMAGE_QUALITY_TIERS[name].renderQuality === quality) || 'ultra';
}
const requestedMaterialMode = viewerParams.get('material');
let materialMode = MATERIAL_MODES.includes(requestedMaterialMode)
  ? requestedMaterialMode
  : 'asset_routing';
const requestedGlassMode = viewerParams.get('glass');
let glassMode = ['game', 'flat', 'off'].includes(requestedGlassMode)
  ? requestedGlassMode
  : 'game';
const requestedEnvironmentMode = viewerParams.get('environment');
// 「照明」の選択肢の「Xbox」（2026-11-28）は、場面は Horizon Home ソフト（home_soft）のまま、照明の組（SCENE_LIGHTING_LOOKS）
// だけを xbox にする。塗装の色の補正・ガラス・接地影など home_soft に結び付いた処理は標準と同じに保つ。
let environmentMode = ['home_soft', 'studio', 'bands', 'sweep', 'reference'].includes(requestedEnvironmentMode)
  ? requestedEnvironmentMode
  : 'home_soft';
const requestedReflectionAngle = Number(viewerParams.get('reflection-angle'));
let reflectionAngle = Number.isFinite(requestedReflectionAngle)
  ? THREE.MathUtils.clamp(requestedReflectionAngle, -90, 90)
  : 0;
function defaultReflectionStrengthForEnvironment(mode) {
  return mode === 'home_soft' ? 1.35 : 1.0;
}

// ---- 場面の照明の組（2026-11-28） ----
// 標準の場面（home_soft）の照明の値を 1 か所にまとめ、「標準」（今までの照明＝選択肢の Horizon Home ソフト）と「Xbox」
// （Xbox のガレージの写真に合わせた照明＝選択肢の Xbox）を切り替える。変えるのは照明と場面だけ（露出・背景・床・光の色と強さ・環境の映り込みの部屋・接地影の
// 濃さ）。塗装の色（色の補正・材質の値）は変えない。車種ごとの補正は持たない。研究用の環境（studio など）には使わない。
// 標準の値は、この表を作る前のコードの値と同じ（既定の見た目は変わらない）。
// Xbox の値の根拠：Xbox のガレージの写真（3960・4354 の真横）と同じ車・同じ向きの画像の、車体の同じ所・背景・床の
// 色の差を数えて合わせた（2026-11-28 の照明の変更の記録）。ガレージは明るい暖色の壁と天井の
// 白い帯の部屋で、金属系の塗装の側面はその映り込みで明るく見える。
//   lights：光ごとの [色, 標準の強さに掛ける倍率]。hemi は [空の色, 地の色, 倍率]。
//   environment：映り込みの部屋（PMREM）。room＝部屋の箱の色、panelGain＝今の照明の板の明るさの倍率、
//     basePanels: false＝今の照明の板を置かず walls の面だけで部屋を作る、
//     walls＝部屋の面 [幅, 高さ, 色, 明るさの倍率, 位置, 向き]、sigma＝映り込みのぼかし。
//   environmentIntensity：反射の強さ（画面の「反射の強さ」）に掛ける倍率。shadow：接地影の濃さに掛ける倍率。
// Xbox のガレージの映り込みの面。車は原点の近くで前が +z。部屋の箱（18×10×24、天井 y=5）の中に置く。
// 床 y=-0.7、壁は床から y=3.3 まで、その上は部屋の箱の色（天井）。
// 値の根拠（2026-11-28）：4354 の見本 7 枚・3960 の見本 4 枚と同じ角度の画像で、車体の同じ所の色の差（ΔE）を数えて決めた。
// この塗装の映り込みは塗装の色に染まらない（白い映り込み）ため、壁を明るくすると側面は白っぽくなり、3960 の白も飛ぶ。
// 側面の桃色は、映り込みより部屋全体からの拡散の光（部屋の箱の色×反射の強さ）でよく近づくので、壁は控えめにし、
// 部屋の箱を中間の明るさの中立の灰色にした。直接の光（lights）は、この塗装の色にはほとんど効かない。
const GARAGE_FLOOR_Y = -0.7;
const GARAGE_REFLECTION_WALLS = Object.freeze([
  // 床（見本の床の色。艶のある床が壁を映した明るさ）と、床に落ちたスポットライトの光
  [40, 40, 0x6a5c4c, 1.3, [0, GARAGE_FLOOR_Y, 0], [-Math.PI / 2, 0, 0]],
  [1.6, 1.6, 0xfff4e4, 1.6, [3.2, GARAGE_FLOOR_Y + 0.01, 3.0], [-Math.PI / 2, 0, 0]],
  [1.6, 1.6, 0xfff4e4, 1.6, [-3.4, GARAGE_FLOOR_Y + 0.01, -2.6], [-Math.PI / 2, 0, 0]],
  // 車の高さを囲む白〜クリーム色の壁（左右・前後）
  [24, 4.0, 0xf2eee8, 0.6, [8.6, GARAGE_FLOOR_Y + 2.0, 0], [0, -Math.PI / 2, 0]],
  [24, 4.0, 0xf2eee8, 0.6, [-8.6, GARAGE_FLOOR_Y + 2.0, 0], [0, Math.PI / 2, 0]],
  [18, 4.0, 0xf4f0ea, 0.6, [0, GARAGE_FLOOR_Y + 2.0, 11.6], [0, Math.PI, 0]],
  [18, 4.0, 0xeee8de, 0.6, [0, GARAGE_FLOOR_Y + 2.0, -11.6], [0, 0, 0]],
  // 壁の上の縁のオレンジの光の帯（LED）
  [24, 0.14, 0xff8a24, 5, [8.55, GARAGE_FLOOR_Y + 4.05, 0], [0, -Math.PI / 2, 0]],
  [24, 0.14, 0xff8a24, 5, [-8.55, GARAGE_FLOOR_Y + 4.05, 0], [0, Math.PI / 2, 0]],
  [18, 0.14, 0xff8a24, 5, [0, GARAGE_FLOOR_Y + 4.05, 11.55], [0, Math.PI, 0]],
  [18, 0.14, 0xff8a24, 5, [0, GARAGE_FLOOR_Y + 4.05, -11.55], [0, 0, 0]],
  // 暗い天井の斜めのオレンジの帯
  [14, 0.16, 0xff7a1a, 4, [-3.0, 4.95, 3.0], [Math.PI / 2, 0, 0.55]],
  [14, 0.16, 0xff7a1a, 4, [3.5, 4.95, -4.0], [Math.PI / 2, 0, -0.62]],
  // 天井の白い明かり（屋根・ボンネットの映り込み）
  [2.4, 1.2, 0xffffff, 1.2, [0, 4.9, 2.4], [Math.PI / 2, 0, 0]],
  [2.4, 1.2, 0xffffff, 1.2, [0, 4.9, -2.4], [Math.PI / 2, 0, 0]],
]);
const SCENE_LIGHTING_LOOKS = Object.freeze({
  standard: Object.freeze({
    exposure: 1.10,
    background: 0x101112,
    floor: Object.freeze({color: 0x292a29, roughness: 0.34, metalness: 0.04, envMapIntensity: 1.20}),
    lights: Object.freeze({
      hemi: [0xf2f6ff, 0x181615, 1], key: [0xffffff, 1], rim: [0xc9e8ff, 1], top: [0xf7f9ff, 1],
      front: [0xfffbf3, 1], warm: [0xffa24a, 1],
    }),
    environment: Object.freeze({background: 0x0b0c0e, room: 0x1b1918, panelGain: 1, walls: [], sigma: 0.12}),
    environmentIntensity: 1,
    shadow: 1,
  }),
  xbox: Object.freeze({
    exposure: 1.06,
    background: 0x4a4339,
    floor: Object.freeze({color: 0x141312, roughness: 0.42, metalness: 0.04, envMapIntensity: 0.7}),
    lights: Object.freeze({
      hemi: [0xfff6ea, 0x5a4e40, 1.35], key: [0xfff8ee, 0.85], rim: [0xfff1dc, 1], top: [0xffffff, 1],
      front: [0xfffbf3, 1], warm: [0xffa24a, 1],
    }),
    // Xbox のガレージ：標準の照明の板は使わず（basePanels: false）、ガレージの面だけで部屋を作る。
    // 天井（room）、床、車の高さを囲む白〜クリーム色の壁、壁の上の縁と天井のオレンジの光の帯、天井の白い明かり。
    // 床（Viewer の床の材質）は、明るい部屋を映して白く飛ばないよう暗く・粗くした。
    environment: Object.freeze({background: 0x2a2622, room: 0x8a8682, panelGain: 1, sigma: 0.12, basePanels: false,
      walls: GARAGE_REFLECTION_WALLS}),
    environmentIntensity: 1.9,
    shadow: 1,
  }),
  // ガレージ（2026-12-13）：映り込みに、ゲームのガレージの環境マップ（原本の pgc3291_garage_cubemap_01 の鏡面の立方体。
  // 利用者の PC のゲームの原本からサーバーが読む。gameEnvironmentCube('garage')）を使う。光・床・露出・背景は Xbox風 と同じ。
  // 原本の映り込みは暗い倉庫（灰色の壁・床と天井の白い照明の帯）で、明るいショールームの Xbox の見本とは場所が違うので、
  // Xbox風 とは別の選択肢にした。cubeGain は原本の値（HDR の線形）に掛ける倍率で、Xbox風 の部屋と同じ程度の明るさ
  // （車体の側面・屋根の映り込みの明るさ）に合わせた（2026-12-13 の撮影で決めた）。原本が無い・GPU が BC6H を
  // 受け取れないときは、Xbox風 の部屋（walls）で映り込みを作る。
  garage: Object.freeze({
    exposure: 1.06,
    background: 0x2c2a27,
    floor: Object.freeze({color: 0x141312, roughness: 0.42, metalness: 0.04, envMapIntensity: 0.7}),
    lights: Object.freeze({
      hemi: [0xfff6ea, 0x5a4e40, 1.35], key: [0xfff8ee, 0.85], rim: [0xfff1dc, 1], top: [0xffffff, 1],
      front: [0xfffbf3, 1], warm: [0xffa24a, 1],
    }),
    environment: Object.freeze({background: 0x2a2622, room: 0x8a8682, panelGain: 1, sigma: 0.12, basePanels: false,
      walls: GARAGE_REFLECTION_WALLS, gameCube: 'garage', cubeGain: 6.0}),
    environmentIntensity: 1.9,
    shadow: 1,
  }),
  // スタジオ（ゲーム）（2026-12-23）：ゲームのオートショーのスタジオ（原本の pgc3001_autoshow_cubemap_01 の鏡面の立方体。
  // 利用者の PC のゲームの原本からサーバーが読む）で、映り込み・まわりの光（PMREM の拡散）・見える背景を作る。
  // 部屋は Xbox の見本の背景と同じ（天井の大きな白い明かり・クリーム色の折れた壁とオレンジの線・HORIZON の看板・艶のある床）。
  // 原本の値（HDR の線形）は、天井の明かり 約 2〜5、壁 0.03〜0.3、床の向き（−Y）はほぼ 0（床は立方体に入っていない）。
  // 原本の拡散の立方体（cubediff_main）は、鏡面の立方体を余弦で重ねた値と一致し、上：横 ＝ 0.68：0.14（約 4.8 倍）。
  // この画面の PMREM の拡散でも、白い球の上と横の比は約 4.9 倍で、向きの釣り合いは原本どおりになる。
  // 車を照らす光のほとんどが天井の明かりなので、上を向く面は明るく、横の面は壁の帯と暗い床を映して上下の差が大きい。
  // 光（lights）は、接地の影を落とす主の光だけを弱く残し、ほかは使わない（明かりは立方体の中にある）。
  //   cubeGain：原本の値に掛ける倍率（映り込みとまわりの光）。cubeYaw：立方体を y 軸で回す角度（ラジアン。0 で見本の
  //     背景の向き（右の横から見て左に白いアーチ・右に H のロゴ、前から見て後ろに HORIZON の看板）と合う）。
  //   cubeFloorGain・cubeFloorBand：地平より下の向きの倍率と、暗くし始める高さ（y）。立方体の地平のすぐ下は、遠くの床に
  //     映った壁で明るいが、ゲームでは車のそばの床は暗い（車体の下側が暗く映る）ので暗くする。
  //   cubeHighlight：明かりの面（原本の輝度が [0] から [1] で上がる所）を [2] 倍にする。ゲームの見本は、上を向く面の
  //     明るい映り込みと横の面の中ほどの暗さの差がこの画面のトーンの写しより大きいので、明かりだけを強めた。
  //   cubeTint：立方体に掛ける色（見本の部屋のクリーム色の色合い。原本の立方体はほぼ無彩色）。
  //   backdrop：見える背景に同じ立方体を貼る。backdropGain：背景の明るさの倍率（cubeGain に掛ける）。
  //   floorScale：床を広げる倍率（背景の床とつなぐ）。床は暗く艶のある床にし、映り込みで部屋の明るさを映す。
  //   sigma：PMREM の前のぼかし（ラジアン）。0.04 では、黒い艶のある車体に映る明かりの帯・看板・壁のオレンジの線が
  //     ぼけて見えなかった（2026-12-24、368・2872）。0.01 で見本のようにくっきり映る（0 では明かりの縁に段が出る）。
  //     粗い段（拡散の光）の明るさはほとんど変わらない。一辺はほかの照明と同じ 256 のまま（変えると、映り込みの画像の
  //     大きさが全部の材質のシェーダーに入っているため、照明を選んだときに全部のシェーダーを作り直して約 8 秒止まる）。
  // 値は、見本（2992・4354・3960）と同じ角度の撮影で、車体の上の面・横の面・背景・床の明るさを並べて決めた。
  // 原本が無い・GPU が BC6H を受け取れないときは、Xbox風 の部屋（walls）と背景の色で描く。
  showroom: Object.freeze({
    exposure: 1.06,
    background: 0x2a2622,
    floor: Object.freeze({color: 0x140d13, roughness: 0.2, metalness: 0.0, envMapIntensity: 0.4}),
    lights: Object.freeze({
      hemi: [0xfff6ea, 0x3a3430, 0.0], key: [0xfff4e6, 0.35], rim: [0xfff1dc, 0], top: [0xffffff, 0],
      front: [0xfffbf3, 0], warm: [0xffa24a, 0],
    }),
    environment: Object.freeze({background: 0x2a2622, room: 0x8a8682, panelGain: 1, sigma: 0.01, basePanels: false,
      walls: GARAGE_REFLECTION_WALLS, gameCube: 'autoshow', cubeGain: 2.4, cubeYaw: 0, cubeFloorGain: 0.15,
      cubeFloorBand: [-0.15, 0.05], cubeHighlight: [0.6, 1.2, 1.8], cubeTint: [1, 0.92, 0.78],
      backdrop: true, backdropGain: 0.75, floorScale: 4,
      room: Object.freeze({min: Object.freeze([-7, 0, -11]), max: Object.freeze([7, 9, 9]), probe: Object.freeze([0, 0.6, 0])}),
      floorMirror: Object.freeze({f0: 0.04, strength: 1, mirrorLod: 0.5, roomLod: 1})}),
    environmentIntensity: 1.0,
    shadow: 1,
  }),
});
// スタジオ（ゲーム）の値の試しの上書き（研究用。window.__lo4fh6StudioTune で、ページを開き直さずに値を替えて撮る）。
// null のときは表の値のまま
let studioTunedLook = null;
const SCENE_LIGHTING_NAMES = Object.freeze(Object.keys(SCENE_LIGHTING_LOOKS));
// 「照明」の選択肢のうち、場面は home_soft のまま照明の組だけを替える物（Xbox風・ガレージ・スタジオ（ゲーム））
const SCENE_LIGHTING_CHOICES = Object.freeze(['xbox', 'garage', 'showroom']);
let sceneLighting = SCENE_LIGHTING_CHOICES.includes(requestedEnvironmentMode) ? requestedEnvironmentMode : 'standard';
let sceneLightingPreferenceApplied = false;
// 「照明」の選択肢の値（home_soft で照明の組が xbox なら 'xbox'、ほかは環境の名前）。URL の environment も同じ値。
function environmentChoice() {
  return environmentMode === 'home_soft' && SCENE_LIGHTING_CHOICES.includes(sceneLighting) ? sceneLighting : environmentMode;
}
// 今の場面の照明の組。標準の場面（home_soft）でないときは標準の組（研究用の環境は今までの値を使う）。
function sceneLightingLook() {
  const name = environmentMode === 'home_soft' ? sceneLighting : 'standard';
  return name === 'showroom' && studioTunedLook ? studioTunedLook : SCENE_LIGHTING_LOOKS[name];
}
function sceneEnvironmentIntensity() {
  return reflectionStrength * sceneLightingLook().environmentIntensity;
}

// ---- 照明の色（2026-12-09） ----
// 照明の欄の「照明の色」。照明の組（ゲーム風・Xbox風・スタジオ風）の上に、場面の光の色合いを重ねる。標準は今までの色のまま
// （どの値にも手を付けない）。昼・夕暮れ・夜は次のように変える（材質のシェーダーは作り直さない。映り込みの部屋（PMREM）は作り直す）。
// - 光：上からの光（半球の光の空の側・上の光）は sky、横からの光（縁・前の光）は envSide、半球の光の地の側は ground、
//   主の光（影を落とす光）は sun の色にする。明るさは、元の光の色の明るさ（輝度）を保ったまま色だけを替えてから、色の値
//   （1 を超えてよい）を掛ける。ガレージのオレンジの明かり（warm）は色を変えず accent を掛ける。
// - 映り込みの部屋：天井を向く面と部屋の箱の天井は envTop、壁は envSide、床は envBottom を掛ける（ガレージの壁の見える部屋も同じ）。
// - 背景の色は envSide を掛ける。どの値にも gain を掛ける（ゲームの自動の露出の代わりに、光と映り込みの明るさを戻す。灯にも同じ gain を掛ける）。
//   露出（トーンの写しの明るさ）は変えない。露出を上げると、光を受けない模様の光る色・背景の明るい物まで明るくなるため
//   （夜は、まわりの光は暗く、灯は gain の分だけ明るくなり、ライトが映える）。
// 色の根拠：ゲームの原本 media/timeofday/TimeOfDayA.xml の曲線を、朝 8:00・昼 12:00・夕方 17:00・夕暮れ 18:30・薄明 19:30・
// 夜 23:00 で読んだ値の、昼に対する比。時刻は、曲線の形がはっきり変わる所から選んだ（8:00 は日の光の倍率 SunColorMult が
// 0.15→1 に上がり灯の SwitchOnLights が 1→0 になる直後、17:00 は地平の色 AtmosphereBottomColour が青から黄へ変わる所、
// 19:30 は日の光の倍率が 0.15 に落ち SwitchOnLights が 1 になった直後で、地平に暖かい色が残る所）。
//   朝・夕方・薄明の sun・sky・envSide は、それぞれ SunColor×SunColorMult・CarHLColourTop・AtmosphereBottomColour の比
//   （1 を超える夕方の地平は 1 に収めた。薄明の地平は、昼の地平が青い分だけ比が大きく出て、壁が明るい橙になり青い時刻に見え
//   なかったので、比の 0.15 倍にした。空の上の光より少し暗い暖かい色）。ground・envBottom は HLBottomColour の比の半分（夕暮れ・夜で、比のままでは
//   横の面が明るくなりすぎたのと同じ理由）。gain は場面の明るさ（空と日の光の輝度）が夕暮れ・夜の間に並ぶように選んだ。
//   sun：SunColor×SunColorMult の比（夕暮れ 0.839,0.497,0.094・夜 0.020,0.035,0.123）。
//   sky・envTop：夜は CarHLColourTop の比（0.0195,0.0447,0.0933）。夕暮れは比（0.340,0.389,0.452）の青みが見本の上の面
//     （桃がかった白）と合わないので、明るさを保って見本に寄せた。
//   envSide：夕暮れは AtmosphereBottomColour（地平の色）の比の向き（1,0.416,0.010）を、夜は地平がほぼ黒なので暗い灰にした。
//   ground・envBottom：HLBottomColour の比は昼の床が暗い分だけ大きく出て、夜の横の面が明るくなりすぎる（見本は横が暗い）ので、
//     夕暮れ・夜とも空の値より暗くした。
// - 灯（2026-12-09 の 2 回目）：灯（前照灯・尾灯の発光・床へ落とす光）は時刻で明るさの変わらない光で、ゲームでは場面の
//   露出がそのまま掛かる（暗い場面ほど露出が上がり、灯が明るく見える。media/timeofday/TimeOfDay.xml の
//   toneAdaptiveExposure も暗い場面ほど露出を足す：明るい 0.001・暗い 0.437・とても暗い 1.3）。この画面は露出を変えず、
//   場面の光に gain を掛けて露出の代わりにしているので、灯にも同じ gain を掛ける（lampLightBoost）。光の輪（原本の
//   LightPresets.bin の glow の値。carLampGlows）は、昼のガレージの Xbox の画像では見えない（明るい場面では露出が低い）
//   ので、gain が 1 の時刻（標準・昼・夕方）は出さず、(gain−1)÷(夜の gain−1) の量で出す（lampGlowAmount）。
// 昼は比が 1 なので、光の色を中立の白にそろえるだけ（今の光の青み・黄みを除く）。saturation（輝度の灰へ寄せる割合）と gain は、
// Xbox の見本の画像（3960 の夜・夕暮れ）と並べて決めた（2026-12-09 の照明の色の変更の記録）。研究用の照明（反射帯など）には使わない。
const LIGHT_COLOR_LOOKS = Object.freeze({
  standard: null,
  // 朝 8:00（日が昇った直後。低い日の橙と、まだ暗い青みの空、黄緑がかった地平。灯はちょうど消える所）
  morning: Object.freeze({
    sun: [0.744, 0.429, 0.067], sky: [0.270, 0.319, 0.385], ground: [0.10, 0.13, 0.19],
    envTop: [0.270, 0.319, 0.385], envSide: [0.641, 0.577, 0.323], envBottom: [0.10, 0.13, 0.19],
    saturation: 0.9, accent: 0.7, gain: 1.6,
  }),
  day: Object.freeze({
    sun: [1, 1, 1], sky: [1, 1, 1], ground: [1, 1, 1],
    envTop: [1, 1, 1], envSide: [1, 1, 1], envBottom: [1, 1, 1], accent: 1, gain: 1,
  }),
  // 夕方 17:00（日が傾いた明るい黄金色の時間。空はまだ明るく、地平は黄みがかる）
  afternoon: Object.freeze({
    sun: [0.919, 0.711, 0.276], sky: [0.628, 0.656, 0.692], ground: [0.28, 0.29, 0.33],
    envTop: [0.628, 0.656, 0.692], envSide: [1.0, 0.73, 0.38], envBottom: [0.28, 0.29, 0.33],
    saturation: 1.0, accent: 1, gain: 1.0,
  }),
  dusk: Object.freeze({
    sun: [0.839, 0.497, 0.094], sky: [0.45, 0.36, 0.42], ground: [0.10, 0.09, 0.08],
    envTop: [0.45, 0.36, 0.42], envSide: [1.0, 0.42, 0.06], envBottom: [0.10, 0.09, 0.08],
    saturation: 1.0, accent: 0.7, gain: 1.15,
  }),
  // 薄明 19:30（日の入りの後。日の光はほぼ無く、青い空と、地平に残る暖かい色。灯が点く）
  twilight: Object.freeze({
    sun: [0.089, 0.050, 0.016], sky: [0.202, 0.253, 0.319], ground: [0.09, 0.11, 0.18],
    envTop: [0.202, 0.253, 0.319], envSide: [0.112, 0.065, 0.004], envBottom: [0.09, 0.11, 0.18],
    saturation: 0.8, accent: 0.4, gain: 2.5,
  }),
  night: Object.freeze({
    sun: [0.020, 0.035, 0.123], sky: [0.0195, 0.0447, 0.0933], ground: [0.008, 0.011, 0.022],
    envTop: [0.0195, 0.0447, 0.0933], envSide: [0.006, 0.006, 0.008], envBottom: [0.008, 0.011, 0.022],
    saturation: 0.7, accent: 0.2, gain: 4.5,
  }),
});
const LIGHT_COLOR_NAMES = Object.freeze(Object.keys(LIGHT_COLOR_LOOKS));
// URL の light-color（standard／morning／day／afternoon／dusk／twilight／night）は試しの上書きで、あれば保存した値より先に使う
const lightColorUrlParam = viewerParams.get('light-color');
let lightColor = LIGHT_COLOR_NAMES.includes(lightColorUrlParam) ? lightColorUrlParam : 'standard';
// 今の照明の色の値。標準と、研究用の照明（反射帯など）では null（何も変えない）
function lightColorLook() {
  if (!['home_soft', 'studio'].includes(environmentMode)) return null;
  return LIGHT_COLOR_LOOKS[lightColor] || null;
}
// 色の値 [r, g, b]（線形）を、輝度の灰へ寄せてから THREE.Color にする
function lightColorTint(values, look) {
  const [r, g, b] = values;
  const saturation = look.saturation ?? 1;
  const luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const gain = look.gain ?? 1;
  return new THREE.Color(luma + (r - luma) * saturation, luma + (g - luma) * saturation, luma + (b - luma) * saturation)
    .multiplyScalar(gain);
}
// 光の色を、元の色の輝度を保った中立の白に、照明の色の値を掛けた色にする
function setTintedLightColor(color, baseHex, values, look) {
  color.setHex(baseHex);
  const luma = 0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b;
  color.copy(lightColorTint(values, look)).multiplyScalar(luma);
}
// 映り込みの部屋・ガレージの見える部屋の面の色に掛ける値（向きで天井・壁・床を分ける）。照明の色が無ければ null
function lightColorSurfaceTint(look, normalY, positionY) {
  if (!look) return null;
  if (normalY > 0.7 || normalY < -0.7) return lightColorTint(positionY > 0 ? look.envTop : look.envBottom, look);
  return lightColorTint(look.envSide, look);
}
function lightColorPlaneTint(look, rotation, positionY) {
  if (!look) return null;
  const normal = new THREE.Vector3(0, 0, 1).applyEuler(new THREE.Euler(rotation[0], rotation[1], rotation[2]));
  return lightColorSurfaceTint(look, normal.y, positionY);
}
// 部屋の箱（BoxGeometry、内側を見る）の材質。照明の色があれば面ごと（+x, -x, 天井, 床, +z, -z）に色を掛ける
function lightColorRoomMaterial(baseColor, look) {
  if (!look) return new THREE.MeshBasicMaterial({color: baseColor, side: THREE.BackSide});
  return [0, 0, 1, -1, 0, 0].map(normalY => new THREE.MeshBasicMaterial({
    color: new THREE.Color(baseColor).multiply(lightColorSurfaceTint(look, normalY === 0 ? 0 : 1, normalY)),
    side: THREE.BackSide,
  }));
}
let reflectionStrengthExplicit = viewerParams.has('reflection-strength');
const requestedReflectionStrength = reflectionStrengthExplicit
  ? Number(viewerParams.get('reflection-strength'))
  : Number.NaN;
let reflectionStrength = Number.isFinite(requestedReflectionStrength)
  ? THREE.MathUtils.clamp(requestedReflectionStrength, 0.5, 2.5)
  : defaultReflectionStrengthForEnvironment(environmentMode);
const requestedRenderQuality = viewerParams.get('render-quality');
let renderQuality = ['reference', 'high', 'standard', 'minimum'].includes(requestedRenderQuality)
  ? requestedRenderQuality
  : 'reference';
const requestedAAMode = viewerParams.get('aa');
let aaMode = ['off', 'soft', 'standard', 'strong', 'very_strong'].includes(requestedAAMode)
  ? requestedAAMode
  : 'off';
const requestedCompareMode = viewerParams.get('compare');
let compareMode = ['off', 'split', 'difference', 'heatmap', 'flicker'].includes(requestedCompareMode)
  ? requestedCompareMode
  : 'off';
let compareSplit = 50;
let differenceGain = 6;
// 今の画質の段（診断と、次の段の足し込み・差し替えの比べに使う）。描画品質から決まる
let displayPreset = imageQualityTierFor(renderQuality);
let lastRenderableMaterialMode = 'asset_routing';
let pendingReloadState = null;
try {
  const stored = window.sessionStorage.getItem('lo4fh6-viewer-reload-state-v1');
  if (stored) pendingReloadState = JSON.parse(stored);
  window.sessionStorage.removeItem('lo4fh6-viewer-reload-state-v1');
} catch (_error) {
  pendingReloadState = null;
}
let wheelsVisible = new URLSearchParams(window.location.search).get('wheels') !== '0';
const requestedWheelSource = String(viewerParams.get('wheel-source') || 'source-verified').toLowerCase();
// GameDB が無い（ブリッジが ?gamedb=missing を付ける）：車輪は簡易表示、ゲームのロゴのステッカーは省いてある。
// no-car は、GameDB はあるがこの車が無い（ゲームの更新で追加された車など）。ロゴのステッカーは出す。
const gamedbCarMissing = viewerParams.get('gamedb') === 'no-car';
// estimated・estimated-car は、GameDB（または この車）が無く、車輪をゲームのファイルから推し量った大きさで表示している
const gamedbEstimated = String(viewerParams.get('gamedb') || '').startsWith('estimated');
const gamedbMissing = viewerParams.get('gamedb') === 'missing' || gamedbCarMissing || gamedbEstimated;
// ボディキット（?body-kit=部品の番号）と部品の選択肢（?parts=FrontBumper:365001,Hood:365002）。同じ車種の次のペイントへ
// 入れ替えるときは、Python が今の選択を URL に付けて渡す（2026-11-30）。入れ替えで URL が変わるので、swapPaint で読み直す。
let requestedBodyKitPartId = Number(viewerParams.get('body-kit'));
let requestedPartOptions = parsePartOptionsParam(viewerParams.get('parts'));
let partOptionCatalog = [];
let activePartOptions = new Map();
// URL の body-kit が一覧にあって、それを使っているか（引き継ぐ元として Python へ知らせる。2026-11-30）
let bodyKitExplicitlySelected = false;
// 読み込んで元のモデルに加えた重ね合わせ（'種類:番号'）。切り替えのたびに読み直さない。
const loadedPartOptionKeys = new Set();
let partOptionSwitching = false;
if (!['proxy', 'stock', 'game-fit', 'source-verified'].includes(requestedWheelSource)) throw new Error(`未対応の車輪表示方式: ${requestedWheelSource}`);
const wheelSource = requestedWheelSource;
// 確認済み原本材質は通常入口で自動適用。車輪はsource-verifiedかつ厳密な元SHA一致のみ。
// ミラー・アンテナ・非塗装Trimは元MatI/ModelBinの既存署名ゲートで車種共通に判定。
const sourceWheelStandardAutoEnabled = wheelSource === 'source-verified' && sourceNeutralResearch;
const sourceAccessoryStandardAutoEnabled = sourceNeutralResearch;
// 原本Wheel材質の三段階を照合。ファイル名・SHA・Texture画像を外部へ送らない。
// 研究用source-verifiedのみに限定し、描画順/Shader/Blend/形状は変更しない。
const SOURCE_WHEEL_MATERIAL_ORIGIN = 'fh6-local-original-modelbin-materialbin-shaderbin-texture2d-v1';
const sourceWheelMaterialAudit = { glb:0, declared:null, variants:new Map(), delivered:false };
let receivedWheelGlbAudit = null;
// 同じ車の次のペイントへの差し替えでは、前に受け取った車の GLB のデータ（lastMeshBuffer）をそのまま使い回す
// （GLTFLoader は受け取ったデータを変えない）。同じデータから求める物（SHA-256・ホイールの調べ）は、データごとに
// 1 回だけ求める（2026-11-20。差し替えのたびに約 35 ms 求め直していた）。データの大きさが変わっていれば
// （手放された ArrayBuffer など）求め直す。求めるのに失敗したときは覚えない（次も以前と同じく求め直す）。
const meshBufferFacts = new WeakMap();
function meshBufferFact(buffer, name, compute) {
  let facts = meshBufferFacts.get(buffer);
  if (!facts || facts.byteLength !== buffer.byteLength) {
    facts = {byteLength: buffer.byteLength, values: new Map()};
    meshBufferFacts.set(buffer, facts);
  }
  if (!facts.values.has(name)) facts.values.set(name, compute());
  return facts.values.get(name);
}
function meshBufferSha256(buffer) {
  const forget = error => {
    meshBufferFacts.get(buffer)?.values.delete('sha256');
    throw error;
  };
  return meshBufferFact(buffer, 'sha256', () => crypto.subtle.digest('SHA-256', buffer)
    .then(digest => [...new Uint8Array(digest)].map(n => n.toString(16).padStart(2, '0')).join(''))
    .catch(forget));
}
// GLTFLoaderで生成されたTHREE材質とは別に、GLB JSONが主張する原本材質を監査する。
// 生成GLBに署名済み材質が存在するのに描画側が0件なら、その不一致を隠さない。
// 新しい第一者GLBは独立したメタデータ名を永続化する。
// 受入済みFEOW・Glass・BodyKit・Wheel処理を変更しないため、
// GLTFLoader後・描画前処理前にメモリ内だけで互換別名を付ける。
function adaptFirstpartyChassisMetadata(gltf) {
  const scenes = gltf?.parser?.json?.scenes || [];
  if (!scenes.some(scene => scene?.extras?.lo4fh6_format === 'lo4fh6_source_chassis_scene_v1')) return gltf;
  const names = new Set(['role', 'source_entry', 'source_mesh_name', 'material_name',
    'part_type', 'instance_identity', 'stock_part', 'part_option_ids', 'draw_groups',
    'allowed_sides', 'projection_sides', 'material_binding_hash', 'part_options',
    'base_visible', 'source_wheel_name', 'game_fit', 'body_kit_overlay']);
  const expose = values => {
    if (!values || typeof values !== 'object') return;
    for (const [key, value] of Object.entries(values)) {
      if (!key.startsWith('lo4fh6_')) continue;
      const suffix = key.slice(7);
      if (!names.has(suffix) && !suffix.startsWith('wheel_') && !suffix.startsWith('tire_')) continue;
      const prior = 'lo4_' + suffix;
      if (Object.prototype.hasOwnProperty.call(values, prior)
          && JSON.stringify(values[prior]) !== JSON.stringify(value)) {
        throw new Error('Conflicting first-party GLB metadata: ' + suffix);
      }
      values[prior] = value;
    }
  };
  gltf?.scene?.traverse?.(node => { expose(node.userData); expose(node.geometry?.userData); });
  expose(gltf?.scene?.userData);
  return gltf;
}

// 同じ車の差し替えで、車体の GLB を解析し直さない（2026-11-20、FH6 に近づける案 ③）。最初に解析した場面は
// 描かずに持ち（形・画像・材質はページに残す）、読み込みのたびに場面の写しを作る。写しは形と画像を共有し、
// 材質だけを写す（同じ材質を共有していた部品どうしは、写しでも 1 つの材質を共有する）。読み込みの処理は
// 写しの材質を差し替える・部品を外すので、持っている場面は変わらない。GLB のデータが変われば解析し直す。
let pristineMeshGltf = null;

function cloneMeshGltf(gltf) {
  const scene = SkeletonUtils.clone(gltf.scene);
  // 原本の照合（ホイールの材質など）は、場面の部品・材質から GLB の番号を parser.associations で引く。写しの部品と
  // 材質にも元の対応を付けた表を作り、元の parser を土台にした parser に持たせる（元の表は変えない）。
  const parser = gltf.parser;
  const associations = new Map(parser?.associations || []);
  const pairObjects = (source, copy) => {
    const association = parser?.associations?.get(source);
    if (association) associations.set(copy, association);
    for (let index = 0; index < source.children.length; index++) {
      pairObjects(source.children[index], copy.children[index]);
    }
  };
  pairObjects(gltf.scene, scene);
  const materials = new Map();
  const cloneMaterial = material => {
    if (!material?.isMaterial) return material;
    if (!materials.has(material)) {
      const copy = material.clone();
      const association = parser?.associations?.get(material);
      if (association) associations.set(copy, association);
      materials.set(material, copy);
    }
    return materials.get(material);
  };
  scene.traverse(node => {
    if (!node.material) return;
    node.material = Array.isArray(node.material) ? node.material.map(cloneMaterial) : cloneMaterial(node.material);
  });
  const clonedParser = parser ? Object.create(parser, {associations: {value: associations}}) : parser;
  return {...gltf, scene, scenes: [scene], parser: clonedParser};
}

// reuseFrom（前に解析した場面）を渡すと、同じ部品の形（頂点・索引のバイトが同じ物）は前の場面の形を使う
// （段階に分けた表示で次の段の GLB を解析したとき、描いている車体の形を GPU へ送り直さない。2026-11-23）。
function parsedMeshGltf(buffer, reuseFrom = null) {
  if (pristineMeshGltf?.buffer === buffer) return Promise.resolve(cloneMeshGltf(pristineMeshGltf.gltf));
  return newGltfLoader().parseAsync(buffer, '').then(adaptFirstpartyChassisMetadata).then(gltf => {
    if (reuseFrom?.scene) reuseEqualGeometries(gltf.scene, reuseFrom.scene);
    pristineMeshGltf = {buffer, gltf};
    return cloneMeshGltf(gltf);
  });
}

// 段階に分けた表示（2026-11-23）：次の段の GLB の部品のうち、前の段の GLB に同じ名前・同じ順で同じ形（属性の種類・
// 数・バイト、索引、区切り、形の userData）がある物は、前の段の形の物に差し替える。後から足す部品（ホイール・
// タイヤ・ブレーキ）は差し替えない（前の段では描いていない）。差し替えた数を返す。
function reuseEqualGeometries(targetScene, sourceScene) {
  const meshesOf = root => {
    const list = [];
    root?.traverse(child => { if (child.isMesh && child.geometry?.isBufferGeometry) list.push(child); });
    return list;
  };
  const sources = new Map();
  for (const mesh of meshesOf(sourceScene)) {
    const key = String(mesh.name || '');
    if (!sources.has(key)) sources.set(key, []);
    sources.get(key).push(mesh);
  }
  let reused = 0;
  for (const mesh of meshesOf(targetScene)) {
    const candidates = sources.get(String(mesh.name || ''));
    const source = candidates?.shift();
    if (!source || source.geometry === mesh.geometry) continue;
    const partType = String(mesh.userData?.lo4_part_type || mesh.geometry?.userData?.lo4_part_type || '');
    if (PROGRESSIVE_PENDING_PART_TYPES.has(partType)) continue;
    if (!sameGeometryData(source.geometry, mesh.geometry)) continue;
    mesh.geometry = source.geometry;
    reused += 1;
  }
  return reused;
}

function canonicalJson(value) {
  if (Array.isArray(value)) return '[' + value.map(canonicalJson).join(',') + ']';
  if (value && typeof value === 'object') {
    return '{' + Object.keys(value).sort().map(key => JSON.stringify(key) + ':' + canonicalJson(value[key])).join(',') + '}';
  }
  return JSON.stringify(value);
}

function sameAttributeData(a, b) {
  if (!a || !b) return a === b;
  // 区切りのある属性（車体の形の GLB の詰めた法線。KHR_mesh_quantization で 4 バイト幅。2026-11-28）は、
  // 区切り・位置・数と、区切りの並び全体のバイトで比べる
  if (a.isInterleavedBufferAttribute || b.isInterleavedBufferAttribute) {
    if (!a.isInterleavedBufferAttribute || !b.isInterleavedBufferAttribute) return false;
    if (a.itemSize !== b.itemSize || a.count !== b.count || a.normalized !== b.normalized || a.offset !== b.offset
        || a.data.stride !== b.data.stride || a.data.count !== b.data.count) return false;
    return sameAttributeData(new THREE.BufferAttribute(a.data.array, 1), new THREE.BufferAttribute(b.data.array, 1));
  }
  if (a.itemSize !== b.itemSize || a.count !== b.count || a.normalized !== b.normalized
      || a.array?.constructor !== b.array?.constructor || a.array.byteLength !== b.array.byteLength) return false;
  const length = a.array.byteLength;
  const wide = length % 4 === 0 && a.array.byteOffset % 4 === 0 && b.array.byteOffset % 4 === 0;
  const left = wide ? new Uint32Array(a.array.buffer, a.array.byteOffset, length / 4)
    : new Uint8Array(a.array.buffer, a.array.byteOffset, length);
  const right = wide ? new Uint32Array(b.array.buffer, b.array.byteOffset, length / 4)
    : new Uint8Array(b.array.buffer, b.array.byteOffset, length);
  for (let index = 0; index < left.length; index++) if (left[index] !== right[index]) return false;
  return true;
}

function sameGeometryData(a, b) {
  const names = Object.keys(a.attributes).sort();
  if (names.join('\n') !== Object.keys(b.attributes).sort().join('\n')) return false;
  if (Object.keys(a.morphAttributes || {}).length || Object.keys(b.morphAttributes || {}).length) return false;
  if (JSON.stringify(a.groups) !== JSON.stringify(b.groups)
      || a.drawRange.start !== b.drawRange.start || a.drawRange.count !== b.drawRange.count) return false;
  if (canonicalJson(a.userData || {}) !== canonicalJson(b.userData || {})) return false;
  if (!sameAttributeData(a.index, b.index)) return false;
  return names.every(name => sameAttributeData(a.attributes[name], b.attributes[name]));
}

// GPU でペイントの画像（アトラス）を作る（loadPackage と、段階に分けた表示の第 0 段から使う）。作った画像を返す。
async function buildPaintAtlasTexture(runtime) {
  let paintTexture = null;
  // 契約不一致・入力欠落・WebGL障害時は明示エラー。CPUペイント経路なし。
  if (renderContract?.cpu_shadow_policy !== 'gpu-only'
      || renderContract?.paint_rasterizer !== 'webgl2-only'
      || renderContract?.files?.paint) {
    throw new Error('GPU-only paint contract is required; CPU paint is removed.');
  }
  if (!runtime?.gpu_livery_runtime?.available) {
    throw new Error('GPU-only paint runtime inputs are unavailable; CPU fallback is removed.');
  }
  phase('materials', getLanguage() === 'ja' ? 'GPUペイントを準備しています…' : 'Preparing GPU livery paint…');
  reportViewerStage('gpu_paint_start');
  if (Array.isArray(renderContract?.sections) && renderContract.sections.length === 0) {
    // 交通の車など、原本の Masks.xml に貼れる面が 1 つも無い車（ゲームでもペイントを貼れない）。
    // 透明な 1×1 の画像をペイントの代わりにして、車体の色だけで出す（2026-12-13）。
    const empty = trackTexture(new THREE.DataTexture(new Uint8Array(4), 1, 1));
    empty.colorSpace = THREE.SRGBColorSpace;
    empty.flipY = false;
    empty.needsUpdate = true;
    setGpuPaintStatus(true);
    viewerEvent('gpu-livery-no-paint-surfaces', 'original Masks.xml has no valid section', {sections: 0});
    gpuOnlyPaintCompleted = true;
    reportViewerStage('gpu_paint_ready');
    return empty;
  }
  const gpuAtlasStart = performance.now();
  // ペイントの画像は描画の側の文脈で作る（2026-11-28。画像の中身は別の文脈のキャンバスで作って写すのと同じ）。
  // 作った PNG を調べる道（atlasPngProbeRequested）だけは、キャンバスが要るので今までどおり別の文脈で作る。
  const shared = !atlasPngProbeRequested;
  // 区画ごとの描き方（三角形の展開）は別の糸で作る（planWorker。作り方・結果は同じ）。
  const gpuResult = await buildProductionGpuPaintAtlas(renderContract, shared ? {
    sharedGl: gl, resetSharedState: resetRendererState, anisotropy: qualityProfile().anisotropy,
    planWorker: true,
  } : {planWorker: true});
  timings.gpuAtlasBuildMs = Math.round(performance.now() - gpuAtlasStart);
  if (!gpuResult?.usedGpu || !(shared ? gpuResult.atlasTexture : gpuResult.atlasCanvas)
      || (gpuResult.rejectedSections || []).length) {
    throw new Error('GPU-only paint atlas incomplete: ' + String(gpuResult?.reason || 'no render target'));
  }
  if (gpuResult?.profile) {
    timings.gpuAtlasTileRenderMs = Math.round(gpuResult.profile.tileRenderMs || 0);
    timings.gpuAtlasComposeMs = Math.round(gpuResult.profile.composeMs || 0);
    timings.gpuAtlasPlanBuildMs = Math.round(gpuResult.profile.planBuildMs || 0);
    timings.gpuAtlasWebglRenderMs = Math.round(gpuResult.profile.webglRenderMs || 0);
  }
  if (gpuResult?.planStats) {
    // 区画の描き方を作った別の糸の数と、その作りの時間の合計・いちばん長い区画（2026-11-28 の 2 回目）
    timings.gpuAtlasPlanWorkers = gpuResult.planStats.workers;
    timings.gpuAtlasPlanWorkerMs = Math.round(gpuResult.planStats.workerMs);
    timings.gpuAtlasPlanMaxSectionMs = Math.round(gpuResult.planStats.maxSectionMs);
  }
  if (atlasPngProbeRequested) atlasPngProbeCanvas = gpuResult.atlasCanvas;
  let texture;
  if (shared) {
    // 作った WebGLTexture をそのまま使う（three.js は載せ直さない。標本の設定・ミップは作るときに済んでいる）。
    // image の大きさは、使う GPU のメモリーの見積もり（resourceBytes）のため。
    const raw = gpuResult.atlasTexture;
    texture = new THREE.ExternalTexture(raw);
    texture.image = {width: gpuResult.atlasSize[0], height: gpuResult.atlasSize[1]};
    texture.addEventListener('dispose', () => gl.deleteTexture(raw));
    if (viewerDisposed) {
      texture.dispose();
      throw new Error('Viewer closed.');
    }
    texture = trackTexture(texture);
  } else {
    texture = trackTexture(new THREE.CanvasTexture(gpuResult.atlasCanvas));
    gpuAtlasCanvases.add(gpuResult.atlasCanvas);
  }
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.flipY = false;
  texture.wrapS = THREE.ClampToEdgeWrapping;
  texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.anisotropy = qualityProfile().anisotropy;
  if (!shared) texture.needsUpdate = true;
  paintTexture = texture;
  setGpuPaintStatus(true);
  showRasterOmissionNotice(gpuResult.rasterOmissions, gpuResult.rasterOmittedLayerCount);
  viewerEvent('gpu-livery-production-active', String(gpuResult.reason || ''), {
    sections: gpuResult.sections, gpuOnly: true,
  });
  await reportGpuLiveryProductionAdapter(gpuResult);
  gpuOnlyPaintCompleted = true;
  reportViewerStage('gpu_paint_ready');
  return paintTexture;
}

// ペイントの画像が同じ目録から作れるか（区画の領域と GPU の配置が同じなら、作った画像を使い回してよい）。
function paintAtlasSignature(contract) {
  const sections = Array.isArray(contract?.sections) ? contract.sections : [];
  return JSON.stringify([contract?.paint_size || [], contract?.quality_scale || 0, sections.map(section => [
    section?.section, section?.slot_index, section?.source_region, section?.paint_region, section?.mask_page,
    section?.mask_channel, section?.mask_sha256, section?.gpu_paint_adapter])]);
}

function sourceWheelDeclaredMaterialClaims(gltf) {
  const document = gltf?.parser?.json || {};
  const materials = Array.isArray(document.materials) ? document.materials : [];
  const meshes = Array.isArray(document.meshes) ? document.meshes : [];
  const signedMaterialIds = new Set();
  for (let i = 0; i < materials.length; i++) {
    if (materials[i]?.extras?.lo4fh6_original_source_wheel_texture === SOURCE_WHEEL_MATERIAL_ORIGIN) {
      signedMaterialIds.add(i);
    }
  }
  let signedWheelPrimitives = 0;
  for (const mesh of meshes) {
    if ((mesh?.extras?.lo4fh6_part_type ?? mesh?.extras?.lo4_part_type) !== 'WheelStyle') continue;
    for (const primitive of Array.isArray(mesh.primitives) ? mesh.primitives : []) {
      if (Number.isInteger(primitive?.material) && signedMaterialIds.has(primitive.material)) {
        signedWheelPrimitives++;
      }
    }
  }
  return { signedMaterials:signedMaterialIds.size, signedWheelPrimitives,
    sourceOnly:true, gltfLoaderMaterialVerified:false, pixelParityApproved:false };
}

function verifiedSourceWheelMap(mesh) {
  return isVerifiedSourceWheelMap(mesh);
}
function countVerifiedSourceWheelMaps(root) {
  let found=0;
  root?.traverse?.(mesh => { if (verifiedSourceWheelMap(mesh)) found++; });
  return found;
}

// 差し替え（swapPaint）で URL が変わったときに読み直せるように、読む部分を関数にしている。
function parseRequestedPartSelection() {
  const raw = viewerParams.get('part-selection');
  if (!raw) return new Map();
  try {
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return new Map();
    return new Map(Object.entries(parsed)
      .map(([partType, value]) => [String(partType), Number(value)])
      .filter(([partType, value]) => partType && Number.isInteger(value)));
  } catch (_error) {
    return new Map();
  }
}
let requestedPartSelection = parseRequestedPartSelection();
let inspectionWheels = null;
wheelsCheckbox.checked = wheelsVisible;
imageQualitySelect.value = displayPreset;
materialModeSelect.value = materialMode;
glassModeSelect.value = glassMode;
environmentModeSelect.value = environmentChoice();
reflectionAngleInput.value = String(reflectionAngle);
reflectionAngleOutput.value = `${Math.round(reflectionAngle)}°`;
reflectionAngleControl.classList.toggle('hidden', !['sweep', 'reference'].includes(environmentMode));
reflectionStrengthInput.value = String(reflectionStrength);
reflectionStrengthOutput.value = `${reflectionStrength.toFixed(2)}×`;
aaModeSelect.value = aaMode;
compareModeSelect.value = compareMode;
compareSplitInput.value = String(compareSplit);
compareSplitOutput.value = `${Math.round(compareSplit)}%`;
differenceGainInput.value = String(differenceGain);
differenceGainOutput.value = `${differenceGain.toFixed(differenceGain % 1 === 0 ? 0 : 1)}×`;
languageSelect.value = getLanguage();
applyTranslations(document);

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
// CustomToneMapping は、露出が正なら ACES と同じ計算（installXboxDisplayGamut）。置き換えられなかったときは ACES のまま。
// 照明の組を切り替えてもトーンの写しの種類は変わらないので、材質のシェーダーは作り直さない。
renderer.toneMapping = xboxDisplayGamutInstalled ? THREE.CustomToneMapping : THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = lo4ToneMappingExposureFor(environmentMode === 'home_soft' ? sceneLightingLook().exposure : 1.12);
// r202：表示専用の接地影。透過Shadow Catcherを明示的に使用し、
// 床材の材質を変更せず、参照ツールの影計算式との同等性も主張せずに
// 接地影の濃さだけを制御する。
const groundShadowRequested = viewerParams.get('ground-shadow') !== '0';
const requestedGroundShadowStrength = viewerParams.has('ground-shadow-strength')
  ? Number(viewerParams.get('ground-shadow-strength'))
  : Number.NaN;
const groundShadowStrength = Number.isFinite(requestedGroundShadowStrength)
  ? THREE.MathUtils.clamp(requestedGroundShadowStrength, 0.0, 0.65)
  : 0.28;
renderer.shadowMap.enabled = groundShadowRequested;
// three.js r185 は PCFSoftShadowMap を、最初の影の描画のときに PCFShadowMap へ置き換える（非推奨）。シェーダーの鍵は
// 影の形を含むので、置き換えの前に作ったシェーダー（温め）は、最初の描画で全部作り直しになっていた。初めから
// PCFShadowMap にする（描かれる影は今までと同じ。2026-11-30）
renderer.shadowMap.type = THREE.PCFShadowMap;
const gl = renderer.getContext();
// Three.js の画像の写し（copyTextureToTexture）は、写す前に画素の読み方の設定（UNPACK_ROW_LENGTH など 5 つ）を
// 覚えていなければ gl.getParameter で問い合わせる。問い合わせは GPU の側の返事を待つので、ペイントの画像を作った直後の
// 部品の画像の変換で、ページの糸が 30〜40 ms 止まっていた（2026-11-28 の 3 回目）。Three.js の状態を初めに戻す
// （renderer.resetState）と、GL の値は 0 になり、覚えは空になる。その値（0）を Three.js の状態の覚えに入れておく
// （GL へは同じ値を設定するだけで、返事は待たない）。
function primeRendererUnpackState() {
  for (const name of ['UNPACK_ROW_LENGTH', 'UNPACK_IMAGE_HEIGHT', 'UNPACK_SKIP_PIXELS', 'UNPACK_SKIP_ROWS',
    'UNPACK_SKIP_IMAGES']) {
    renderer.state.pixelStorei(gl[name], 0);
  }
}
function resetRendererState() {
  renderer.resetState();
  primeRendererUnpackState();
}
primeRendererUnpackState();
// シェーダーの文の「#define SHADER_NAME <材質の名前>」を、どの材質でも同じ文にする（2026-11-28）。Three.js は同じ
// 形のシェーダーを 1 つにまとめるが、文の中の名前は最初に作った材質の名前になる。ブラウザーは作ったシェーダーを文で
// 覚えて次から使い回す（作り直しが 1 つ 130〜160 ms → 約 7 ms）のに、名前が車や開く順で変わるため、同じ形でも
// 毎回作り直していた（ホイール・タイヤの材質の名前など）。この行は GLSL の計算に使わない（名前の印だけ）。
{
  const shaderSource = gl.shaderSource.bind(gl);
  gl.shaderSource = (shader, source) => shaderSource(shader, typeof source === 'string'
    ? source.replace(/^#define SHADER_NAME .*$/m, '#define SHADER_NAME lo4fh6') : source);
}
// ShaderはThree.jsの厳密な通常検証を維持し、URLで検証を遅延・並列化しない。
const debugRenderer = gl.getExtension('WEBGL_debug_renderer_info');

let gpuLiveryCapabilityReported = false;
let gpuLiveryCapabilityReportInFlight = false;

async function reportGpuLiveryRuntimeCapability() {
  if (gpuLiveryCapabilityReported || gpuLiveryCapabilityReportInFlight) return gpuLiveryCapabilityReported;
  const nativeApi = window.pywebview?.api;
  if (!nativeApi?.report_gpu_livery_capability) return false;
  gpuLiveryCapabilityReportInFlight = true;
  const webgl2 = typeof WebGL2RenderingContext !== 'undefined' && gl instanceof WebGL2RenderingContext;
  // Three.js所有GLの状態を同期復元してからpywebviewの非同期APIを呼ぶ。
  // 旧実装は4x4プローブFBOをawaitの間バインドしたままにしていた。
  const probe = webgl2 ? probeWebgl2Rgba8RenderTarget(gl) : {
    webgl2: false, offscreen_framebuffer: false, rgba8_render_target: false,
    probe_reason: 'no_webgl2', framebuffer_status: null, gl_error: null, context_lost: false,
  };
  try {
    const result = await nativeApi.report_gpu_livery_capability({
      captured_unix: Date.now() / 1000,
      webgl2,
      offscreen_framebuffer: probe.offscreen_framebuffer,
      rgba8_render_target: probe.rgba8_render_target,
      probe: {
        reason: probe.probe_reason,
        framebuffer_status: probe.framebuffer_status,
        gl_error: probe.gl_error,
        context_lost: probe.context_lost,
      },
      limits: {
        max_texture_size: Number(gl.getParameter(gl.MAX_TEXTURE_SIZE) || 0),
        max_renderbuffer_size: Number(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE) || 0),
        max_texture_image_units: Number(gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS) || 0),
      },
    });
    // プローブ一時失敗を成功として固定せず、既存の短時間再試行を生かす。
    gpuLiveryCapabilityReported = Boolean(result?.ok && probe.rgba8_render_target);
    return gpuLiveryCapabilityReported;
  } catch (error) {
    viewerEvent('gpu-livery-capability-report-failed', error?.message || String(error));
    return false;
  } finally {
    gpuLiveryCapabilityReportInFlight = false;
  }
}

async function reportGpuLiveryProductionAdapter(result) {
  const nativeApi = window.pywebview?.api;
  if (!nativeApi?.report_gpu_livery_adapter_result) return false;
  try {
    const response = await nativeApi.report_gpu_livery_adapter_result({
      used_gpu: Boolean(result?.usedGpu),
      reason: String(result?.reason || ''),
      rejected_sections: Array.isArray(result?.rejectedSections) ? result.rejectedSections : [],
      gpu_section_count: Number(result?.gpuSectionCount || 0),
      sections: Array.isArray(result?.sections) ? result.sections : [],
    });
    return Boolean(response?.ok);
  } catch (error) {
    viewerEvent('gpu-livery-production-report-failed', error?.message || String(error));
    return false;
  }
}

function installGpuLiveryRuntimeCapabilityHandshake() {
  const tryReport = () => { void reportGpuLiveryRuntimeCapability(); };
  // pywebviewによるwindow.pywebview.apiの注入は非同期で行われる。
  // 通常Viewerの読込が先に完了することがあるため、準備完了イベントと
  // 回数を制限した再試行の両方で報告する。
  // reportGpuLiveryRuntimeCapability()側で成功通知の重複を抑止する。
  window.addEventListener('pywebviewready', tryReport);
  document.addEventListener('pywebviewready', tryReport);
  for (const delayMs of [0, 250, 1000, 3000, 8000]) {
    window.setTimeout(tryReport, delayMs);
  }
}

function qualityProfile() {
  // 画素の上限は PC のメモリー（navigator.deviceMemory）で縮めない（2026-11-28。以前は 8 GB 未満で半分にしていた）
  if (renderQuality === 'reference') {
    return {
      dprCap: 4,
      pixelBudget: 25165824,
      minimumPixelBudget: 14680064,
      targetWidth: 4096,
      anisotropy: renderer.capabilities.getMaxAnisotropy(),
      label: 'Reference',
      forceSupersample: true,
    };
  }
  if (renderQuality === 'high') {
    return {
      dprCap: 3,
      pixelBudget: 12582912,
      anisotropy: renderer.capabilities.getMaxAnisotropy(),
      label: 'High',
      forceSupersample: false,
    };
  }
  if (renderQuality === 'minimum') {
    return {
      dprCap: 1,
      pixelBudget: 2500000,
      anisotropy: Math.min(2, renderer.capabilities.getMaxAnisotropy()),
      label: 'Minimum',
      forceSupersample: false,
    };
  }
  return {
    dprCap: 2,
    pixelBudget: 8388608,
    anisotropy: Math.min(4, renderer.capabilities.getMaxAnisotropy()),
    label: 'Standard',
    forceSupersample: false,
  };
}
const graphicsDevice = {
  renderer: gl.getParameter(debugRenderer ? debugRenderer.UNMASKED_RENDERER_WEBGL : gl.RENDERER),
  vendor: gl.getParameter(debugRenderer ? debugRenderer.UNMASKED_VENDOR_WEBGL : gl.VENDOR),
  maxTextureSize: renderer.capabilities.maxTextureSize,
  maxAnisotropy: renderer.capabilities.getMaxAnisotropy(),
};

// 描画の調子の記録と知らせ（2026-12-13。render-health.mjs）。起動時に描き手の名前を記録し、CPU 描画（ソフトウェア描画）
// なら印を付けて知らせる。表示中は約 5 秒ごとに FPS・描画の画素数・画質の段を記録し、低い FPS が続いたら画質を下げる
// 操作を促す。品質は勝手に変えない。知らせは種類ごとに同じ起動中 1 回だけ、閉じられる。
graphicsDevice.softwareRenderer = softwareRendererMatch(graphicsDevice.renderer, graphicsDevice.vendor);
const renderFpsMonitor = createFpsMonitor();
const renderHealthNoticeShown = {software: false, lowFps: false};
let renderHealthLastSample = null;
let renderHealthSampleCount = 0;
function reportViewerPerformance(kind, details = {}) {
  const payload = {kind, ...details};
  console.info('LO4FH6_VIEWER_PERF:' + JSON.stringify(payload));
  const api = window.pywebview?.api;
  if (typeof api?.report_viewer_performance !== 'function') return false;
  try {
    Promise.resolve(api.report_viewer_performance(payload)).catch(() => false);
    return true;
  } catch (_error) {
    return false;  // 記録できなくても表示は続ける
  }
}
function renderHealthNotice(kind) {
  const box = document.querySelector('#render-health-notice');
  if (!box || renderHealthNoticeShown[kind]) return;
  // GPU で描けていない知らせを出したら、低い FPS の知らせは重ねて出さない（原因は同じ）
  if (kind === 'lowFps' && renderHealthNoticeShown.software) return;
  // 並べて比べる窓には「表示の調整」（画質）が無いので、開けない設定の案内は出さない（2026-12-24）
  if (kind === 'lowFps' && sideBySide) return;
  renderHealthNoticeShown[kind] = true;
  const text = box.querySelector('[data-render-health-text]');
  const settingsButton = box.querySelector('[data-render-health-settings]');
  const key = kind === 'software' ? 'render_health.software' : 'render_health.low_fps';
  text.dataset.i18n = key;
  text.textContent = t(key);
  box.dataset.kind = kind;
  // 画質の設定へ行くボタンは、下げられる段があるときだけ出す
  settingsButton.hidden = !lowerImageQualityTier(imageQualitySelect.value);
  box.hidden = false;
  reportViewerPerformance('notice', {notice: kind, imageQuality: imageQualitySelect.value});
}
function installRenderHealthNotice() {
  const box = document.querySelector('#render-health-notice');
  if (!box) return;
  box.querySelector('[data-render-health-close]')?.addEventListener('click', () => { box.hidden = true; });
  box.querySelector('[data-render-health-settings]')?.addEventListener('click', () => {
    // 「表示の調整」を開いて画質の欄へ移るだけ。段は利用者が選ぶ
    const menu = document.querySelector('#viewer-display-settings');
    if (menu) menu.open = true;
    imageQualitySelect.focus();
    box.hidden = true;
  });
}
installRenderHealthNotice();
// pywebview の口は後から注入されるので、起動時の描き手の記録は口が届いたときにも送る（1 回だけ）
let renderHealthDeviceReported = false;
function reportRenderDevice() {
  if (renderHealthDeviceReported) return;
  renderHealthDeviceReported = reportViewerPerformance('device', {
    renderer: String(graphicsDevice.renderer || ''),
    vendor: String(graphicsDevice.vendor || ''),
    software: graphicsDevice.softwareRenderer || '',
    renderQuality,
  });
}
reportRenderDevice();
window.addEventListener('pywebviewready', reportRenderDevice);
if (graphicsDevice.softwareRenderer) renderHealthNotice('software');
function renderHealthFrame(now) {
  if (!firstFrameReady) return;
  renderFpsMonitor.frame(now);
  const sample = renderFpsMonitor.sample(now);
  if (!sample || sample.fps === null) return;  // 止まっていた（描いていない）間は記録しない
  renderHealthLastSample = sample;
  renderHealthSampleCount += 1;
  // 記録は最初の 12 回（約 1 分）は毎回、その後は 12 回に 1 回（約 1 分ごと）。知らせの判断は毎回行う
  const logSample = renderHealthSampleCount <= 12 || renderHealthSampleCount % 12 === 0;
  if (logSample) reportViewerPerformance('fps', {
    fps: sample.fps, frames: sample.frames, activeMs: sample.activeMs, low: sample.low,
    width: renderWidth, height: renderHeight, pixelRatio: renderPixelRatio,
    pixels: Math.round(renderWidth * renderHeight), renderQuality, imageQuality: imageQualitySelect.value,
    software: graphicsDevice.softwareRenderer || '',
  });
  if (renderFpsMonitor.takeNoticeDue()) {
    renderHealthNotice(graphicsDevice.softwareRenderer ? 'software' : 'lowFps');
  }
}

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x090b0e);
const camera = new THREE.PerspectiveCamera(36, 1, 0.01, 1000);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.075;
// 運転席の視点では、左右のドラッグの向きを逆にする（上下はそのまま。本物の窓での確かめで、目の前の点の周りを回す
// 向きが首を振る向きと逆に感じられたため。2026-12-07）。外の視点・自動回転は今までどおり。
if (typeof controls._rotateLeft === 'function') {
  const rotateLeftAroundTarget = controls._rotateLeft.bind(controls);
  controls._rotateLeft = angle => rotateLeftAroundTarget(driverViewState ? -angle : angle);
}
// 自動回転の速さ：もとの速さ 0.65 に倍率を掛ける。標準は 2 倍、選べるのは 1〜3 倍（2026-11-22）。
// 選んだ倍率は Viewer の設定に保存し、次に開いたときは /api/manifest の viewer_preferences で受け取る。
const AUTO_ROTATE_BASE_SPEED = 0.65;
const AUTO_ROTATE_SPEED_CHOICES = [1, 1.5, 2, 2.5, 3];
const AUTO_ROTATE_SPEED_DEFAULT = 2;
function applyAutoRotateSpeed(multiplier) {
  const value = AUTO_ROTATE_SPEED_CHOICES.includes(Number(multiplier)) ? Number(multiplier) : AUTO_ROTATE_SPEED_DEFAULT;
  controls.autoRotateSpeed = AUTO_ROTATE_BASE_SPEED * value;
  if (rotateSpeedSelect) rotateSpeedSelect.value = String(value);
  return value;
}
applyAutoRotateSpeed(AUTO_ROTATE_SPEED_DEFAULT);

// 追跡している形・画像の出し入れを数える（資源の大きさの数え直しを、変わったときだけにするため。2026-11-21）
let trackedResourceVersion = 0;
class TrackedResourceSet extends Set {
  add(value) {
    if (!this.has(value)) trackedResourceVersion += 1;
    return super.add(value);
  }
  delete(value) {
    const removed = super.delete(value);
    if (removed) trackedResourceVersion += 1;
    return removed;
  }
  clear() {
    if (this.size) trackedResourceVersion += 1;
    super.clear();
  }
}
const trackedGeometries = new TrackedResourceSet();
const trackedMaterials = new Set();
const trackedTextures = new TrackedResourceSet();
const trackedSkeletons = new Set();
let animationFrameId = 0;
let viewerDisposed = false;
let rendererContextReleased = false;
let renderWidth = 0;
let renderHeight = 0;
let renderPixelRatio = 0;
// 窓の大きさを変えている間（2026-12-11）。変えている間は描画面と描画の目標（提示・比べ）を作り直さず、
// 前の大きさの描画面を CSS で引き伸ばして見せる（縦横比だけはカメラに入れるので形は崩れない）。影の図も描き直さない。
// 最後の大きさの変更から RESIZE_SETTLE_MS 経ったら、1 回だけ今の大きさで作り直して描く（見た目は今までと同じに戻る）。
const RESIZE_SETTLE_MS = 150;
let interactiveResizeActive = false;
let interactiveResizeTimer = 0;
let renderRequests = 0;
let renderedFrames = 0;
let modelBounds = null;
let cameraFrameBounds = null;
let studioEnvironmentTarget = null;
let startedAt = performance.now();  // 同じ車の次のペイントへの差し替え（swapPaint）のときは今にする
const loadAbort = new AbortController();
const viewerLoadTimeoutMs = renderQuality === 'reference' ? 90000 : 60000;
const loadTimeout = window.setTimeout(() => failViewer(t('error.timeout', {seconds: viewerLoadTimeoutMs / 1000})), viewerLoadTimeoutMs);
const timings = {};
let modelReady = false;
let firstFrameReady = false;
let frameTime = 0;
let lastFrameAt = 0;
let frameTimeTotal = 0;
let frameTimePeak = 0;
// 資源の予算（2026-11-28 に直した）。段ごとの基本の予算は下の表 GPU_BUDGET_MIB の決まった値。車の資源が分かったら、
// 「車の資源＋倍率 1 の描画面」が必ず入る大きさまで広げる（以前は最低の段の予算が車の画像だけより小さく、
// 「The car exceeds the preview graphics memory budget.」で止まっていた）。予算を超えそうなら描画面の倍率を下げて収める。
// 段ごとの資源の予算（MiB）。値はこの表だけで決める（2026-11-28 に決まった値へ。以前は navigator.deviceMemory から
// 決め、上限 8 のため VRAM の多い PC でもウルトラは 768 MiB で止まっていた）。キーは描画品質の名前（ウルトラは reference）。
// FH6 の最低動作環境の GPU の VRAM（4 GB）から、Windows とほかのアプリの分 約 1 GB を引いた値を上限の目安にした
// （ウルトラ 3072 MiB）。超えるときだけ、最後の手として描画面の倍率を下げて収める
const GPU_BUDGET_MIB = {reference: 3072, high: 2560, standard: 2048, minimum: 1024};
function baseGpuBudgetMiB() {
  return GPU_BUDGET_MIB[renderQuality] || GPU_BUDGET_MIB.standard;
}
const FRAMEBUFFER_BYTES_PER_PIXEL = 40;
function currentGpuBudgetBytes() {
  const base = baseGpuBudgetMiB() * 1024 * 1024;
  const cssPixels = Math.max(1, viewport.clientWidth) * Math.max(1, viewport.clientHeight);
  return Math.max(base, Math.ceil((modelResourceBytes + cssPixels * FRAMEBUFFER_BYTES_PER_PIXEL) / .9));
}
// 予算を超えた記録（止めずに続ける。診断に出す）
let gpuBudgetExceeded = null;
let modelResourceBytes = 0;

function viewerEvent(event, message = '', details = {}) {
  console.info('LO4FH6_VIEWER:' + JSON.stringify({event, message, ...details, diagnostics: viewerDiagnostics()}));
}

let latestViewerStage = 'script_loaded';
function reportViewerStage(stage, detail = '') {
  latestViewerStage = String(stage || 'unknown').slice(0, 50);
  const api = window.pywebview?.api;
  if (!api?.report_viewer_stage) return Promise.resolve(false);
  try {
    return Promise.resolve(api.report_viewer_stage({
      stage: latestViewerStage,
      elapsed_ms: Math.max(0, Math.round(performance.now() - startedAt)),
      detail: String(detail || '').slice(0, 240),
    })).catch(() => false);
  } catch (_error) {
    return Promise.resolve(false);
  }
}
window.addEventListener('pywebviewready', () => reportViewerStage(latestViewerStage));
document.addEventListener('pywebviewready', () => reportViewerStage(latestViewerStage));

// 「Viewerを終了」（2026-11-22）：窓を閉じたときのように隠して残さず、Viewer のプロセスを終える。
// Python の口（quit_viewer）が届いたときだけ出す（ブラウザーで開いたときは出さない）。口の注入は非同期なので、
// 準備完了の知らせと、回数を決めた見直しの両方で確かめる。
const quitViewerButton = document.querySelector('#quit-viewer');
// ペイント無しで開いた車の地の色・仕上げ（2026-12-08。目録の plain_paint があるときだけ出す。plain-paint.mjs）
const plainPaintMenu = installPlainPaintMenu({
  panel: document.querySelector('#viewer-plain-paint'),
  colorSelect: document.querySelector('#plain-paint-color'),
  finishSelect: document.querySelector('#plain-paint-finish'),
  swatch: document.querySelector('#plain-paint-swatch'),
  note: document.querySelector('#plain-paint-note'),
  t, getLanguage, onStatus: message => setStatus(message),
  // 開き直しを頼む前に、今の視点を読み直しの控えに残す（2026-12-09。差し替えでなくページの読み直しで開いたときも、同じ
  // 車なら視点を保つ。差し替えで開けたときは swapPaint が控えを捨てる）
  beforeChange: () => saveViewerReloadState(),
  // 並べる窓では出さない（左右のページは Organizer の 2 つのペイントを比べるため）
  hidden: sideBySide,
  // 2 色目・リム・ブレーキ（2026-12-09）
  partFields: Object.fromEntries(['secondary', 'wheel', 'caliper'].map(key => [key, {
    field: document.querySelector(`#plain-paint-${key}-field`),
    label: document.querySelector(`#plain-paint-${key}-label`),
    select: document.querySelector(`#plain-paint-${key}`),
  }])),
  // 純正のペイントの入・切（2026-12-13）
  stockField: {field: document.querySelector('#plain-paint-stock-field'),
    checkbox: document.querySelector('#plain-paint-stock')},
});
// 前後のペイントへの切り替え（2026-12-26。目録の open_order があるときだけ出す。open-order.mjs）
const openOrderControls = installOpenOrder({
  group: document.querySelector('#open-order'),
  previousButton: document.querySelector('#open-order-previous'),
  nextButton: document.querySelector('#open-order-next'),
  position: document.querySelector('#open-order-position'),
  t, onStatus: setStatus,
  onMove: () => slideshowControls.moved(),
  // 並べる窓では出さない（左右のページは Organizer の 2 つのペイントを比べるため）
  hidden: sideBySide,
});
// 並びのペイントの自動の切り替え（2026-12-31。slideshow.mjs）
const slideshowControls = installSlideshow({
  group: document.querySelector('#slideshow'),
  button: document.querySelector('#slideshow-toggle'),
  select: document.querySelector('#slideshow-seconds'),
  t, onStatus: setStatus, hidden: sideBySide,
  hasOrder: () => openOrderControls.available(),
  onOpened: result => openOrderControls.opened(result),
  rotation: {get: () => controls.autoRotate, set: setSlideshowRotation},
  busy: () => rmCaptureBusy || Boolean(rmCaptureFormat) || partOptionSwitching
    || Boolean(document.querySelector('.lo4-help-backdrop:not([hidden])')),
  onSeconds: value => saveViewerDisplaySetting('slideshow_seconds', value),
});
function updateQuitViewerButton() {
  let available = false;
  try {
    available = typeof window.pywebview?.api?.quit_viewer === 'function';
  } catch (_error) {
    available = false;
  }
  quitViewerButton?.classList.toggle('hidden', !available);
  return available;
}
async function quitViewer() {
  const api = window.pywebview?.api;
  if (!quitViewerButton || typeof api?.quit_viewer !== 'function') return;
  quitViewerButton.disabled = true;
  setStatus(t('status.quitting_viewer'));
  viewerEvent('quit-viewer');
  try {
    const result = await api.quit_viewer();
    if (!result?.ok) throw new Error(result?.reason || 'unavailable');
  } catch (error) {
    quitViewerButton.disabled = false;
    setStatus(t('error.quit_viewer', {message: developerDetailText(error?.message || String(error))}), true);
  }
}
quitViewerButton?.addEventListener('click', () => { void quitViewer(); });
window.addEventListener('pywebviewready', updateQuitViewerButton);
document.addEventListener('pywebviewready', updateQuitViewerButton);
for (const delayMs of [0, 250, 1000, 3000, 8000]) window.setTimeout(updateQuitViewerButton, delayMs);

function phase(name, message) {
  timings[name] = Math.round(performance.now() - startedAt);
  // 段階に分けた表示で次の段を足している間は、足していることの表示のままにする（2026-11-23）
  if (!progressiveStagedLoad) setStatus(message);
  reportViewerStage(name);
  viewerEvent('phase', message);
}

// 止まった理由の文：内部の確かめの文（日本語）は、日本語でないときに英語の前置きを付ける（中身は開発用の値として残す。2026-11-29）
function localizeViewerFailure(reason) {
  const japanese = /[\u3040-\u30ff\u3400-\u9fff]/.test(reason);
  // 日本語の画面で英語だけの内部の失敗の文は、日本語の文に英語の詳しい中身を添えて出す（2026-12-13）
  if (getLanguage() === 'ja') return japanese ? reason : t('error.internal_check_english', {detail: reason});
  if (!japanese) return reason;
  return t('error.internal_check', {detail: reason});
}

// 画像の保存の失敗の文（2026-11-29）。日本語では今までどおり失敗の文（日本語）をそのまま出す。ほかの言語では、
// 失敗に付いた識別子（code。Python の側の失敗は nativeCode）から今の言語の文を選ぶ。識別子の無い内部の確かめの失敗は、
// 決まった文だけを出し、中身（日本語）は開発用の記録（viewerEvent）に残す。
function hasTranslation(key) {
  return t(key) !== key;
}
function captureFailureText(error) {
  const message = String(error?.message || error || '');
  if (getLanguage() === 'ja') return message;
  const nativeKey = error?.nativeCode ? `capture.native.${error.nativeCode}` : '';
  const nativeText = nativeKey && hasTranslation(nativeKey)
    ? t(nativeKey, {detail: String(error?.nativeDetail || '')})
    : t('capture.native.unknown');
  if (error?.code && hasTranslation(error.code)) {
    return t(error.code, {detail: nativeText, ...(error?.values || {})});
  }
  return developerDetailText(message, 'capture.error.internal', 'capture-failure-detail');
}
// Python の側から返った失敗の文（例外の文。日本語のことがある）を、日本語でないときに出す形（2026-11-29）。
// 日本語を含まなければそのまま、含めば決まった文（fallbackKey）を出し、中身は開発用の記録（viewerEvent）に残す。
function developerDetailText(message, fallbackKey = 'error.details_in_log', eventName = 'failure-detail') {
  const text = String(message || '');
  if (getLanguage() === 'ja' || !/[\u3040-\u30ff\u3400-\u9fff]/.test(text)) return text;
  viewerEvent(eventName, text);
  return t(fallbackKey);
}

function failViewer(message) {
  if (viewerDisposed) return;
  const reason = localizeViewerFailure(String(message || 'Viewer startup error'));
  // 別の車へ入れ替える間に重ねた前の車の絵を外す（読み込みの最初に止まったときは、まだ用意されていない）
  try { releaseProgressiveFreezeFrame(); } catch (_error) { /* 用意の前 */ }
  // 元コードのdisposeViewer()はWebGLを強制Context Lostにしており、先行する
  // 実際の例外をGPU障害と誤診していた。先にエラーをWindows側に送ってから
  // Contextは強制ロスせず解放する（正常描画経路は変更しない）。
  setStatus(reason, true);
  if (renderErrorWarning) {
    renderErrorWarning.textContent = reason;
    renderErrorWarning.classList.remove('hidden');
  }
  const delivered = reportViewerStage('error', reason);
  try { viewerEvent('error', reason); } catch (_ignored) {}
  try { installRecoveryControls(); } catch (_ignored) {}
  try { slideshowControls.failed(); } catch (_ignored) { /* 用意の前 */ }
  let finalized = false;
  const finish = () => {
    if (finalized) return;
    finalized = true;
    disposeViewer(false);
  };
  const timeout = window.setTimeout(finish, 900);
  Promise.resolve(delivered).finally(() => { window.clearTimeout(timeout); finish(); });
}

// 知らせの診断の資源の大きさ。追跡している形・画像と描画の大きさが前に数えたときと同じなら、数え直さない
// （差し替え 1 回で知らせは数十あり、そのたびに全部を数えていた。2026-11-21）。予算の確かめは resourceBytes を直接呼ぶ。
let resourceBytesMemo = null;
function resourceBytesForDiagnostics() {
  const key = `${trackedResourceVersion}|${viewerDisposed}|${renderWidth}|${renderHeight}|${renderPixelRatio}`;
  if (resourceBytesMemo?.key !== key) resourceBytesMemo = {key, value: resourceBytes()};
  return {...resourceBytesMemo.value};
}

function resourceBytes() {
  const buffers = new Set();
  for (const geometry of trackedGeometries) {
    for (const attribute of [...Object.values(geometry.attributes), geometry.index]) {
      const buffer = (attribute?.array || attribute?.data?.array)?.buffer;
      if (buffer) buffers.add(buffer);
    }
  }
  let geometryBytes = 0;
  buffers.forEach(buffer => { geometryBytes += buffer.byteLength; });
  let textureBytes = 0;
  trackedTextures.forEach(texture => { textureBytes += textureGpuBytes(texture); });
  const framebuffers = viewerDisposed ? 0 : Math.ceil(renderWidth * renderHeight * renderPixelRatio ** 2 * 40);
  return {geometry: geometryBytes, textures: Math.ceil(textureBytes), framebuffers,
    estimatedGpu: Math.ceil(geometryBytes + textureBytes + framebuffers), budget: currentGpuBudgetBytes(),
    exceeded: gpuBudgetExceeded};
}

// 画像 1 枚のグラフィックスのメモリーの見積もり（2026-11-28）。BC のまま載せる画像（CompressedTexture）は、
// 4×4 画素の 1 ブロックを BC1・BC4 で 8 B、BC2・BC3・BC5・BC6H・BC7 で 16 B と数え、載せるミップマップの段を足す
// （以前は 1 画素 4 B と数え、BC7 の 4 倍に見積もっていた）。ふつうの画像は 1 画素 4 B、ミップマップを作るなら 4/3 倍。
const BC8_FORMATS = new Set([THREE.RGB_S3TC_DXT1_Format, THREE.RGBA_S3TC_DXT1_Format, THREE.RED_RGTC1_Format,
  THREE.SIGNED_RED_RGTC1_Format].filter(value => value !== undefined));
function compressedBlockBytes(format) {
  return BC8_FORMATS.has(format) ? 8 : 16;
}
function textureGpuBytes(texture) {
  const image = texture?.image;
  if (texture?.isCompressedTexture) {
    const levels = Array.isArray(texture.mipmaps) && texture.mipmaps.length ? texture.mipmaps : [image || {}];
    const block = compressedBlockBytes(texture.format);
    let bytes = 0;
    for (const level of levels) {
      const width = Math.max(1, Number(level?.width) || 0);
      const height = Math.max(1, Number(level?.height) || 0);
      bytes += Math.ceil(width / 4) * Math.ceil(height / 4) * block;
    }
    return bytes;
  }
  return (image?.width || 0) * (image?.height || 0) * 4 * (texture?.generateMipmaps ? 4 / 3 : 1);
}

// 予算を超えていれば記録して知らせる（止めない。描画面の倍率は resize で予算に収めてある。2026-11-28）
function noteGpuBudget() {
  const bytes = resourceBytes();
  if (bytes.estimatedGpu <= bytes.budget) {
    gpuBudgetExceeded = null;
    return;
  }
  gpuBudgetExceeded = {estimatedGpu: bytes.estimatedGpu, budget: bytes.budget, pixelRatio: renderPixelRatio};
  viewerEvent('gpu-budget-exceeded', '', {...gpuBudgetExceeded});
}

function trackTexture(texture) {
  if (!texture?.isTexture) return texture;
  if (viewerDisposed) {
    texture.dispose();
    if (typeof texture.image?.close === 'function') texture.image.close();
  } else {
    trackedTextures.add(texture);
  }
  return texture;
}

function trackMaterial(material) {
  for (const item of Array.isArray(material) ? material : [material]) {
    if (!item?.isMaterial) continue;
    for (const value of Object.values(item)) trackTexture(value);
    for (const uniform of Object.values(item.uniforms || {})) {
      const value = uniform?.value;
      if (Array.isArray(value)) value.forEach(trackTexture);
      else trackTexture(value);
    }
    if (viewerDisposed) item.dispose();
    else trackedMaterials.add(item);
  }
  return material;
}

function trackObjectResources(root) {
  root?.traverse(child => {
    if (child.geometry?.isBufferGeometry) {
      if (viewerDisposed) child.geometry.dispose();
      else trackedGeometries.add(child.geometry);
    }
    trackMaterial(child.material);
    if (child.skeleton?.dispose) {
      if (viewerDisposed) child.skeleton.dispose();
      else trackedSkeletons.add(child.skeleton);
    }
  });
  return root;
}

function disposeObjectTree(root) {
  root?.traverse(child => {
    child.geometry?.dispose?.();
    for (const material of Array.isArray(child.material) ? child.material : [child.material]) {
      material?.dispose?.();
    }
  });
}

function createStudioEnvironment(mode = 'studio', sweepDegrees = 0) {
  const studio = new THREE.Scene();
  const homeSoftEnvironment = mode === 'home_soft';
  const referenceEnvironment = mode === 'reference';
  const reflectionBands = mode === 'bands' || mode === 'sweep' || referenceEnvironment;
  const look = sceneLightingLook().environment;
  // ガレージ（2026-12-13）：原本の立方体がまだ無ければ受け取りを始め、届いたら作り直す（それまでは Xbox風 の部屋）
  if (homeSoftEnvironment && look.gameCube) ensureGarageEnvironment();
  const gameCube = homeSoftEnvironment ? gameEnvironmentCube(look.gameCube) : null;
  studio.background = new THREE.Color(homeSoftEnvironment ? look.background : (referenceEnvironment ? 0x020305 : (reflectionBands ? 0x05070a : 0x11171d)));
  // 照明の色（2026-12-09）。標準と研究用の照明では null で、今までと同じ材質・色で作る
  const tint = lightColorLook();
  const room = new THREE.Mesh(
    new THREE.BoxGeometry(18, 10, 24),
    lightColorRoomMaterial(homeSoftEnvironment ? look.room : (referenceEnvironment ? 0x080a0d : (reflectionBands ? 0x101419 : 0x273038)), tint)
  );
  studio.add(room);

  const reflectionGroup = new THREE.Group();
  reflectionGroup.rotation.y = THREE.MathUtils.degToRad((mode === 'sweep' || referenceEnvironment) ? sweepDegrees : 0);
  studio.add(reflectionGroup);

  const panel = (width, height, color, position, rotation, parent = studio) => {
    const panelColor = new THREE.Color(color);
    if (homeSoftEnvironment && look.panelGain !== 1) panelColor.multiplyScalar(look.panelGain);
    const panelTint = lightColorPlaneTint(tint, [rotation.x, rotation.y, rotation.z], position.y);
    if (panelTint) panelColor.multiply(panelTint);
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(width, height),
      new THREE.MeshBasicMaterial({ color: panelColor, side: THREE.DoubleSide })
    );
    mesh.position.copy(position);
    mesh.rotation.set(rotation.x, rotation.y, rotation.z);
    parent.add(mesh);
  };

  if (gameCube) {
    // ゲームのガレージの映り込み（2026-12-13）。原本の立方体を内側から見る球に貼り、照明の色を向きで掛けて PMREM に通す
    studio.remove(room);
    room.geometry.dispose();
    for (const material of Array.isArray(room.material) ? room.material : [room.material]) material.dispose();
    studio.add(garageEnvironmentSphere(gameCube, look.cubeGain, tint, look.cubeYaw || 0, look.cubeFloorGain ?? 1,
      look.cubeFloorBand || [-0.08, 0], look.cubeHighlight || [1, 1, 1], look.cubeTint || [1, 1, 1]));
  } else if (homeSoftEnvironment && look.basePanels === false) {
    // 照明の組の面だけで部屋を作る（Xbox のガレージ。標準の照明の板は置かない）
    for (const [width, height, color, gain, position, rotation] of look.walls) {
      const wallColor = new THREE.Color(color).multiplyScalar(gain);
      const wallTint = lightColorPlaneTint(tint, rotation, position[1]);
      if (wallTint) wallColor.multiply(wallTint);
      const wall = new THREE.Mesh(new THREE.PlaneGeometry(width, height),
        new THREE.MeshBasicMaterial({ color: wallColor, side: THREE.DoubleSide }));
      wall.position.set(...position);
      wall.rotation.set(...rotation);
      reflectionGroup.add(wall);
    }
  } else if (homeSoftEnvironment) {
    // r98：Horizon Home／フォトモード「Soft」の近似。
    // 参照画像には広い上方・前方照明、車体とガラスに映る大きな白い枠、
    // 控えめな暖色アクセント、光沢のある床が見られる。
    // 照明カードは室内の再現ではなく、車体上の安定した反射手掛かりを
    // 再現するため、意図的に簡素な形状とする。
    panel(11.5, 4.6, 0xffffff, new THREE.Vector3(-0.6, 4.65, 0.8), new THREE.Euler(Math.PI / 2, 0.0, 0.04), reflectionGroup);
    panel(8.5, 2.4, 0xf7f5f2, new THREE.Vector3(0.1, 2.4, 7.2), new THREE.Euler(0.0, Math.PI, 0.0), reflectionGroup);
    panel(8.8, 1.1, 0xffffff, new THREE.Vector3(0.0, 3.75, -6.6), new THREE.Euler(0.0, 0.0, 0.0), reflectionGroup);
    panel(0.72, 7.8, 0xffffff, new THREE.Vector3(-6.2, 1.4, 0.8), new THREE.Euler(0.0, 1.20, 0.0), reflectionGroup);
    panel(0.68, 7.2, 0xffffff, new THREE.Vector3(6.0, 1.5, -0.4), new THREE.Euler(0.0, -1.18, 0.0), reflectionGroup);
    panel(5.8, 0.42, 0xff9a32, new THREE.Vector3(4.7, 1.1, -4.9), new THREE.Euler(0.0, -0.70, -0.06), reflectionGroup);
    panel(3.4, 0.30, 0xff7f18, new THREE.Vector3(-3.7, 0.65, -5.7), new THREE.Euler(0.0, 0.56, 0.04), reflectionGroup);
    panel(6.6, 2.8, 0xd7d5cf, new THREE.Vector3(-0.5, 1.0, -7.4), new THREE.Euler(0.0, 0.0, 0.0), reflectionGroup);
  } else if (referenceEnvironment) {
    // r48：反射確認用の環境。室内の写実性よりも、
    // 高コントラストの物体を密に配置して識別しやすくすることを重視する。
    // 広い平面のLivery上でRoughness／Clearcoatの微差を見えるようにする。
    const radius = 7.2;
    const stripColors = [0xffffff, 0xbfeeff, 0xffc4f1, 0xffe2b3];
    const stripWidths = [0.34, 0.62, 0.42, 0.88, 0.30, 0.54, 0.38, 0.74];
    for (let index = 0; index < 16; ++index) {
      const angle = (index / 16) * Math.PI * 2;
      const width = stripWidths[index % stripWidths.length];
      const height = index % 3 === 0 ? 8.6 : (index % 3 === 1 ? 6.4 : 4.8);
      const color = stripColors[index % stripColors.length];
      const x = Math.sin(angle) * radius;
      const z = Math.cos(angle) * radius;
      panel(
        width,
        height,
        color,
        new THREE.Vector3(x, index % 2 === 0 ? 1.6 : 0.6, z),
        new THREE.Euler(0.0, angle + Math.PI, 0.0),
        reflectionGroup
      );
    }
    // 天井・床の広いカードで長いハイライトを作り、
    // 小さな色付きカードで単なる白線よりも反射模様を識別しやすくする。
    panel(9.5, 0.72, 0xffffff, new THREE.Vector3(0.0, 4.6, 1.4), new THREE.Euler(Math.PI / 2, 0.0, 0.10), reflectionGroup);
    panel(6.8, 0.46, 0xbfeeff, new THREE.Vector3(-1.2, 4.3, -2.6), new THREE.Euler(Math.PI / 2, 0.0, -0.24), reflectionGroup);
    panel(5.4, 0.40, 0xffc4f1, new THREE.Vector3(1.7, -3.8, 0.4), new THREE.Euler(-Math.PI / 2, 0.0, 0.18), reflectionGroup);
    panel(3.2, 2.2, 0xffe2b3, new THREE.Vector3(-5.2, 0.4, 4.6), new THREE.Euler(0.0, 2.28, 0.0), reflectionGroup);
  } else if (reflectionBands) {
    // 高コントラストの帯状照明は意図的な人工光。
    // スイープモードでは照明一式を車体の周囲で回転させ、
    // Liveryの位置・材質を変えず文字上のClearcoat反射を移動できる。
    panel(1.0, 8.0, 0xffffff, new THREE.Vector3(-6.0, 1.0, 1.8), new THREE.Euler(0.0, 1.22, 0.0), reflectionGroup);
    panel(0.8, 8.0, 0xd8f6ff, new THREE.Vector3(-3.8, 2.0, -7.0), new THREE.Euler(0.0, 0.34, 0.0), reflectionGroup);
    panel(1.4, 8.0, 0xffffff, new THREE.Vector3(5.6, 1.7, -1.2), new THREE.Euler(0.0, -1.25, 0.0), reflectionGroup);
    panel(8.5, 0.8, 0xfff4e7, new THREE.Vector3(0.0, 4.5, 1.5), new THREE.Euler(Math.PI / 2, 0.0, 0.12), reflectionGroup);
    panel(7.0, 0.55, 0xffffff, new THREE.Vector3(1.0, 2.3, 7.5), new THREE.Euler(0.0, Math.PI, -0.08), reflectionGroup);
  } else {
    panel(6.0, 2.0, 0xffffff, new THREE.Vector3(-3.8, 3.6, 1.5), new THREE.Euler(-0.35, 1.05, 0.15));
    panel(4.5, 1.6, 0xbfeeff, new THREE.Vector3(4.5, 2.3, -3.8), new THREE.Euler(0.0, -0.72, -0.15));
    panel(5.5, 1.2, 0xffffff, new THREE.Vector3(0.0, 4.2, -1.0), new THREE.Euler(Math.PI / 2, 0.0, 0.0));
    panel(3.4, 1.0, 0xfff2dd, new THREE.Vector3(0.5, 1.1, 5.8), new THREE.Euler(0.0, Math.PI, 0.0));
  }

  const pmrem = new THREE.PMREMGenerator(renderer);
  // r278：r277で原作者の暗い金色を復元したが、Home SoftのPMREM sigmaが
  // 反射光源を広げ、Xbox参照にある細かなClearcoatハイライトを弱めていた。
  // シーンカードと照明バランスは維持し、反射プリフィルタのぼかしのみ減らす。
  const environmentSigma = homeSoftEnvironment ? look.sigma : (referenceEnvironment ? 0.012 : (reflectionBands ? 0.035 : 0.09));
  studioEnvironmentTarget = pmrem.fromScene(studio, environmentSigma, 0.1, 50);
  pmrem.dispose();
  disposeObjectTree(studio);
  scene.environment = studioEnvironmentTarget.texture;
  scene.environmentIntensity = sceneEnvironmentIntensity();
}

// ---- ゲームの映り込みの立方体（ガレージ 2026-12-13・スタジオ 2026-12-23） ----
// 照明の「ガレージ」「スタジオ（ゲーム）」を選んだときだけ、サーバーから原本の立方体を BC6H のまま 1 回受け取る
// （ガレージは api/garage-environment、スタジオは api/studio-environment）。
// 受け取る形：LO4CUBE の印（8 バイト）・版・一辺・段の数（各 4 バイト）、続いて面（+X・−X・+Y・−Y・+Z・−Z）ごとに
// 大きい段から順の BC6H（符号なし）の塊。GPU が BPTC を受け取れない・原本が無いときは無いまま（Xbox風 の部屋で描く）。
const GARAGE_CUBE_MAGIC = [0x4c, 0x4f, 0x34, 0x43, 0x55, 0x42, 0x45, 0x00];
const GAME_ENVIRONMENT_CUBE_URLS = Object.freeze({garage: './api/garage-environment', autoshow: './api/studio-environment'});
// 名前 → 受け取った立方体（CompressedCubeTexture）と、受け取りの途中の約束
const gameEnvironmentCubes = new Map();
const gameEnvironmentRequests = new Map();
function gameEnvironmentCube(name) {
  return name ? gameEnvironmentCubes.get(name) || null : null;
}
function loadGameEnvironmentCube(name) {
  if (gameEnvironmentRequests.has(name)) return gameEnvironmentRequests.get(name);
  const started = performance.now();
  const request = (async () => {
    if (!renderer.extensions.has('EXT_texture_compression_bptc')) throw new Error('BPTC is unavailable.');
    const url = GAME_ENVIRONMENT_CUBE_URLS[name];
    if (!url) throw new Error('The environment cube name is unknown.');
    const response = await fetch(url, {signal: loadAbort.signal});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const buffer = await response.arrayBuffer();
    const bytes = new Uint8Array(buffer);
    if (bytes.byteLength < 20 || GARAGE_CUBE_MAGIC.some((value, index) => bytes[index] !== value)) {
      throw new Error('The garage environment header is invalid.');
    }
    const header = new DataView(buffer, 8, 12);
    const size = header.getUint32(4, true);
    const levels = header.getUint32(8, true);
    if (header.getUint32(0, true) !== 1 || !size || size > 4096 || !levels || levels > 13) {
      throw new Error('The garage environment size is invalid.');
    }
    let offset = 20;
    const faces = [];
    for (let face = 0; face < 6; ++face) {
      const mipmaps = [];
      for (let level = 0, side = size; level < levels; ++level, side = Math.max(1, side >> 1)) {
        const length = Math.max(1, Math.ceil(side / 4)) ** 2 * 16;
        if (offset + length > bytes.byteLength) throw new Error('The garage environment is truncated.');
        mipmaps.push({data: bytes.subarray(offset, offset + length), width: side, height: side});
        offset += length;
      }
      faces.push({mipmaps, width: size, height: size, format: THREE.RGB_BPTC_UNSIGNED_Format});
    }
    const texture = new THREE.CompressedCubeTexture(faces, THREE.RGB_BPTC_UNSIGNED_Format, THREE.HalfFloatType);
    texture.colorSpace = THREE.LinearSRGBColorSpace;
    texture.generateMipmaps = false;
    texture.minFilter = THREE.LinearMipmapLinearFilter;
    texture.magFilter = THREE.LinearFilter;
    texture.needsUpdate = true;
    if (viewerDisposed) {
      texture.dispose();
      return null;
    }
    gameEnvironmentCubes.set(name, texture);
    viewerEvent('garage-environment', name, {size, levels, bytes: bytes.byteLength,
      ms: Number((performance.now() - started).toFixed(2))});
    return texture;
  })().catch(error => {
    viewerEvent('garage-environment', name, {unavailable: String(error?.message || error)});
    return null;
  });
  gameEnvironmentRequests.set(name, request);
  return request;
}
// 立方体の画像を引く GLSL（three.js の CubeTexture と同じく x を反転して引く。lo4Yaw で y 軸の周りに回す）
const GAME_CUBE_LOOKUP_GLSL = `vec3 lo4CubeDirection(vec3 direction, float yaw) {
  float c = cos(yaw);
  float s = sin(yaw);
  vec3 turned = vec3(c * direction.x + s * direction.z, direction.y, -s * direction.x + c * direction.z);
  return vec3(-turned.x, turned.yz);
}`;
// 立方体を内側から見る球。色は原本の値 × gain に、照明の色（天井・壁・床の向きで lightColorSurfaceTint と同じ値）を掛ける
function garageEnvironmentSphere(cube, gain, tint, yaw = 0, floorGain = 1, floorBand = [-0.08, 0], highlight = [1, 1, 1],
  cubeTint = [1, 1, 1]) {
  const tintOf = (normalY, positionY) => lightColorSurfaceTint(tint, normalY, positionY) || new THREE.Color(1, 1, 1);
  const material = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      lo4Cube: {value: cube},
      lo4Gain: {value: gain},
      lo4Yaw: {value: yaw},
      lo4FloorGain: {value: floorGain},
      lo4FloorBand: {value: new THREE.Vector2(...floorBand)},
      lo4Highlight: {value: new THREE.Vector3(...highlight)},
      lo4CubeTint: {value: new THREE.Vector3(...cubeTint)},
      lo4Top: {value: tintOf(1, 1)},
      lo4Side: {value: tintOf(0, 0)},
      lo4Bottom: {value: tintOf(-1, -1)},
    },
    vertexShader: `varying vec3 vLo4Direction;
void main() {
  vLo4Direction = normalize(position);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`,
    fragmentShader: `uniform samplerCube lo4Cube;
uniform float lo4Gain;
uniform float lo4Yaw;
uniform float lo4FloorGain;
uniform vec2 lo4FloorBand;
uniform vec3 lo4Highlight;
uniform vec3 lo4CubeTint;
uniform vec3 lo4Top;
uniform vec3 lo4Side;
uniform vec3 lo4Bottom;
varying vec3 vLo4Direction;
${GAME_CUBE_LOOKUP_GLSL}
void main() {
  vec3 direction = normalize(vLo4Direction);
  vec3 source = textureLod(lo4Cube, lo4CubeDirection(direction, lo4Yaw), 0.0).rgb;
  // 明かりの面（原本の値の輝度が lo4Highlight.x〜y の間で上がる所）だけを lo4Highlight.z 倍にする。z が 1 なら原本のまま
  float lo4Luma = dot(source, vec3(0.2126, 0.7152, 0.0722));
  vec3 color = source * lo4CubeTint * lo4Gain * mix(1.0, lo4Highlight.z, smoothstep(lo4Highlight.x, lo4Highlight.y, lo4Luma));
  // 地平より下（床の向き）の明るさの倍率。1 なら原本のまま。lo4FloorBand は暗くし始める高さ（y の下と上）
  color *= mix(lo4FloorGain, 1.0, smoothstep(lo4FloorBand.x, lo4FloorBand.y, direction.y));
  vec3 tint = direction.y > 0.7 ? lo4Top : (direction.y < -0.7 ? lo4Bottom : lo4Side);
  gl_FragColor = vec4(color * tint, 1.0);
}`,
  });
  const sphere = new THREE.Mesh(new THREE.SphereGeometry(20, 64, 32), material);
  sphere.name = 'lo4fh6-garage-environment';
  return sphere;
}
// ガレージ・スタジオの照明を選んでいて、まだ立方体が無ければ受け取り、届いたら映り込み・背景を作り直す
function ensureGarageEnvironment() {
  const name = sceneLightingLook().environment.gameCube;
  if (!name || gameEnvironmentCube(name) || viewerDisposed) return;
  void loadGameEnvironmentCube(name).then(texture => {
    if (texture && sceneLightingLook().environment.gameCube === name && !viewerDisposed) {
      rebuildStudioEnvironment();
      applyStudioBackdrop();
    }
  });
}

// ---- スタジオ（ゲーム）の見える背景（2026-12-23） ----
// 映り込みと同じ立方体を、視点を中心にした大きな球の内側に貼って背景にする。部屋の箱（environment.room）があれば、
// 視点から見た向きの光線が箱の壁に当たる点を、立方体を撮った点から見た向きで引く（壁が車の近くにある部屋として見える。
// 視点を動かすと、近い壁と遠い壁の見え方がずれる）。床は Viewer の床（スタジオの床。箱の床の広さで切る）を描く。
// トーンの写しは場面の物と同じ（ShaderMaterial の toneMapped）。ほかの照明では出さない。
const studioBackdropUniforms = {
  lo4Cube: {value: null},
  lo4Gain: {value: 1},
  lo4Yaw: {value: 0},
  lo4Tint: {value: new THREE.Color(1, 1, 1)},
  // 部屋の箱（映り込みの箱の補正と同じ値を共有する）
  lo4RoomMin: {value: studioBoxProjection.min},
  lo4RoomMax: {value: studioBoxProjection.max},
  lo4RoomProbe: {value: studioBoxProjection.probe},
};
// 部屋の箱で引く向き（GLSL）。origin から direction に進んで箱の壁に当たる点を、立方体を撮った点から見た向きにする。
// 箱が無い（w が 0）・箱に当たらないときは direction のまま（無限に遠い景色）
const STUDIO_ROOM_DIRECTION_GLSL = `vec3 lo4RoomDirection(vec3 origin, vec3 direction, vec4 roomMin, vec4 roomMax, vec3 probe) {
  if (roomMin.w < 0.5) return direction;
  vec3 farPlanes = max((roomMax.xyz - origin) / direction, (roomMin.xyz - origin) / direction);
  float distance = min(min(farPlanes.x, farPlanes.y), farPlanes.z);
  if (!(distance > 0.0)) return direction;
  return normalize(origin + direction * distance - probe);
}`;
const studioBackdrop = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 32), new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  depthTest: false,
  toneMapped: true,
  uniforms: studioBackdropUniforms,
  vertexShader: `varying vec3 vLo4Direction;
void main() {
  vLo4Direction = normalize(position);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`,
  fragmentShader: `uniform samplerCube lo4Cube;
uniform float lo4Gain;
uniform float lo4Yaw;
uniform vec3 lo4Tint;
uniform vec4 lo4RoomMin;
uniform vec4 lo4RoomMax;
uniform vec3 lo4RoomProbe;
varying vec3 vLo4Direction;
${GAME_CUBE_LOOKUP_GLSL}
${STUDIO_ROOM_DIRECTION_GLSL}
void main() {
  vec3 direction = lo4RoomDirection(cameraPosition, normalize(vLo4Direction), lo4RoomMin, lo4RoomMax, lo4RoomProbe);
  gl_FragColor = vec4(textureLod(lo4Cube, lo4CubeDirection(direction, lo4Yaw), 0.0).rgb * lo4Gain * lo4Tint, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`,
}));
studioBackdrop.name = 'lo4fh6-studio-backdrop';
studioBackdrop.renderOrder = -1000;
studioBackdrop.frustumCulled = false;
studioBackdrop.visible = false;
// 球は視点を中心に、カメラの遠い面より少し内側の大きさにする（視点の距離に合わせて遠い面が変わるため、描くたびに合わせる）
studioBackdrop.onBeforeRender = (_renderer, _scene, viewCamera) => {
  studioBackdrop.position.copy(viewCamera.position);
  studioBackdrop.scale.setScalar(Math.max(0.5, (viewCamera.far || 100) * 0.9));
  studioBackdrop.updateMatrixWorld(true);
  // 床の高さは車を読み込むたびに変わるので、部屋の箱も描くたびに合わせる（背景は場面の中で最初に描く）
  applyStudioRoomBox(true);
};
scene.add(studioBackdrop);
// 部屋の箱（environment.room：min・max・probe。y は床からの高さ、x・z は世界の座標。メートル）を、今の床の高さで世界の
// 座標にして、映り込みの箱の補正と背景・床に渡す。on が偽・ひっくり返しているとき（車の外の物を回して描くため）は使わない
function applyStudioRoomBox(on) {
  const room = sceneLightingLook().environment.room;
  const used = Boolean(on && room && studioBoxProjectionInstalled && !vehicleFlipped);
  const box = studioBoxProjection;
  box.min.w = used ? 1 : 0;
  box.max.w = used ? 1 : 0;
  if (!used) return false;
  const floorY = floor.position.y;
  [box.min.x, box.min.y, box.min.z] = [room.min[0], floorY + room.min[1], room.min[2]];
  [box.max.x, box.max.y, box.max.z] = [room.max[0], floorY + room.max[1], room.max[2]];
  [box.probe.x, box.probe.y, box.probe.z] = [room.probe[0], floorY + room.probe[1], room.probe[2]];
  return true;
}
// 照明・照明の色・立方体の届き方に合わせて、背景を出す・消す（床の材質と広さも合わせる）
function applyStudioBackdrop() {
  const look = sceneLightingLook();
  const environment = look.environment;
  const cube = environmentMode === 'home_soft' && environment.backdrop ? gameEnvironmentCube(environment.gameCube) : null;
  const shown = Boolean(cube) && !wheelTireInspectionScope;
  studioBackdrop.visible = shown;
  studioBackdropUniforms.lo4Cube.value = cube;
  studioBackdropUniforms.lo4Gain.value = (environment.backdropGain ?? 1) * (environment.cubeGain ?? 1);
  studioBackdropUniforms.lo4Yaw.value = environment.cubeYaw || 0;
  const tint = lightColorLook();
  studioBackdropUniforms.lo4Tint.value.set(1, 1, 1);
  if (tint) studioBackdropUniforms.lo4Tint.value.copy(lightColorTint(tint.envSide, tint));
  if (environment.cubeTint) studioBackdropUniforms.lo4Tint.value.multiply(new THREE.Color(...environment.cubeTint));
  applyStudioRoomBox(shown);
  applyStudioFloor(shown && Boolean(environment.room), look);
  const floorScale = environmentMode === 'home_soft' && environment.floorScale ? environment.floorScale : 1;
  floor.scale.set(floorScale, floorScale, 1);
  requestRender();
}
// 研究用：スタジオ（ゲーム）の値を上書きして作り直す（{exposure, environmentIntensity, shadow, floor:{…}, lights:{…},
// environment:{…}} の 1 段の重ね。null で表の値に戻す）。撮影の道具が値を詰めるときに使う
window.__lo4fh6StudioTune = tune => {
  const base = SCENE_LIGHTING_LOOKS.showroom;
  studioTunedLook = tune ? {
    ...base, ...tune,
    floor: {...base.floor, ...(tune.floor || {})},
    lights: {...base.lights, ...(tune.lights || {})},
    environment: {...base.environment, ...(tune.environment || {})},
  } : null;
  applyEnvironmentPresentation();
  applyLightProfile(materialMode);
  rebuildStudioEnvironment();
  // 試しの球（白い艶なしの球）：まわりの光の向きごとの明るさを測る（トーンの写しを通さない）
  scene.getObjectByName('lo4fh6-studio-probe')?.removeFromParent();
  if (tune?.probe) {
    const probe = new THREE.Mesh(new THREE.SphereGeometry(0.5, 64, 32),
      new THREE.MeshStandardMaterial({color: 0xffffff, roughness: 1, metalness: 0, toneMapped: false}));
    probe.name = 'lo4fh6-studio-probe';
    probe.position.set(...tune.probe);
    scene.add(probe);
  }
  requestRender();
  return {sceneLighting, cube: Boolean(gameEnvironmentCube(sceneLightingLook().environment.gameCube)),
    backdrop: studioBackdrop.visible, mirrorMs: Number(studioMirrorState.lastMs.toFixed(2)),
    calls: renderer.info.render.calls};
};

function rebuildStudioEnvironment() {
  if (studioEnvironmentTarget) {
    studioEnvironmentTarget.dispose();
    studioEnvironmentTarget = null;
  }
  scene.environment = null;
  if (materialMode !== 'diagnostic') {
    createStudioEnvironment(environmentMode, reflectionAngle);
  }
  requestRender();
}

function isAssetRoutingMode(mode) {
  return ASSET_ROUTING_MODES.includes(mode);
}

function detailNormalTextureForProfile(profile) {
  if (profile === 'carbon_detail_uv0_probe' || profile === 'carbon_detail_texture_uv0_probe') return baseDetailNormalProbeTextures.get(0) || null;
  if (profile === 'carbon_detail_uv1_probe' || profile === 'carbon_detail_texture_uv1_probe') return baseDetailNormalProbeTextures.get(1) || null;
  return baseDetailNormalTexture;
}

function detailMaskTextureForProfile(profile) {
  if (profile === 'carbon_mask_texture_uv0_probe') return baseDetailMaskProbeTextures.get(0) || null;
  if (profile === 'carbon_mask_texture_uv1_probe') return baseDetailMaskProbeTextures.get(1) || null;
  return null;
}

function isCarbonUvProbeMode(mode) {
  return [
    'carbon_detail_uv0_probe', 'carbon_detail_uv1_probe',
    'carbon_detail_texture_uv0_probe', 'carbon_detail_texture_uv1_probe',
    'carbon_mask_texture_uv0_probe', 'carbon_mask_texture_uv1_probe',
  ].includes(mode);
}

function summarizeCarbonUvAttributes(root) {
  const summary = {
    paintMeshes: 0, bothMeshes: 0, missingUv0: 0, missingUv1: 0,
    mismatchedCountMeshes: 0, vertices: 0, maxAbsDelta: 0.0, rmsDelta: 0.0,
    identical: false,
  };
  let sumSquares = 0.0;
  let componentCount = 0;
  root?.traverse(child => {
    if (!child.isMesh || meshCategory(child) !== 'paint') return;
    summary.paintMeshes += 1;
    const uv0 = child.geometry?.getAttribute('uv');
    const uv1 = child.geometry?.getAttribute('uv1');
    if (!uv0) summary.missingUv0 += 1;
    if (!uv1) summary.missingUv1 += 1;
    if (!uv0 || !uv1) return;
    summary.bothMeshes += 1;
    if (uv0.count !== uv1.count) {
      summary.mismatchedCountMeshes += 1;
      return;
    }
    summary.vertices += uv0.count;
    for (let index = 0; index < uv0.count; ++index) {
      const du = Number(uv0.getX(index)) - Number(uv1.getX(index));
      const dv = Number(uv0.getY(index)) - Number(uv1.getY(index));
      const abs = Math.max(Math.abs(du), Math.abs(dv));
      summary.maxAbsDelta = Math.max(summary.maxAbsDelta, abs);
      sumSquares += du * du + dv * dv;
      componentCount += 2;
    }
  });
  summary.rmsDelta = componentCount > 0 ? Math.sqrt(sumSquares / componentCount) : 0.0;
  summary.identical = summary.paintMeshes > 0
    && summary.bothMeshes === summary.paintMeshes
    && summary.mismatchedCountMeshes === 0
    && summary.maxAbsDelta <= 1e-6;
  return summary;
}

function carbonUvAttributeSummaryText() {
  if (!isCarbonUvProbeMode(materialMode) || !carbonUvAttributeSummary) return '';
  const value = carbonUvAttributeSummary;
  if (value.bothMeshes !== value.paintMeshes || value.mismatchedCountMeshes > 0) {
    return t('info.carbon_uv_incomplete', {both: value.bothMeshes, paint: value.paintMeshes});
  }
  const max = Number(value.maxAbsDelta).toExponential(2);
  if (value.identical) {
    return t('info.carbon_uv_identical', {vertices: value.vertices, max});
  }
  return t('info.carbon_uv_different', {
    vertices: value.vertices, max, rms: Number(value.rmsDelta).toExponential(2),
  });
}

function setCompareInfoText(text) {
  const uv = carbonUvAttributeSummaryText();
  compareInfo.textContent = uv ? `${text} · ${uv}` : text;
}

function materialResponseProbe(mode) {
  if (mode === 'asset_routing_roughness') {
    return { roughness: 0.24, clearcoatScaleHomeSoft: null, iblScale: 1.0, infoKey: 'probe.roughness' };
  }
  if (mode === 'asset_routing_roughness_032') {
    return { roughness: 0.32, clearcoatScaleHomeSoft: null, iblScale: 1.0, infoKey: 'probe.roughness_032' };
  }
  if (mode === 'asset_routing_roughness_036') {
    return { roughness: 0.36, clearcoatScaleHomeSoft: null, iblScale: 1.0, infoKey: 'probe.roughness_036' };
  }
  if (mode === 'asset_routing_clearcoat') {
    return { roughness: null, clearcoatScaleHomeSoft: 0.30, iblScale: 1.0, infoKey: 'probe.clearcoat' };
  }
  if (mode === 'asset_routing_ibl') {
    return { roughness: null, clearcoatScaleHomeSoft: null, iblScale: 1.35, infoKey: 'probe.ibl' };
  }
  return { roughness: null, clearcoatScaleHomeSoft: null, iblScale: 1.0, infoKey: null };
}

function materialLightProfileForMode(mode, environment = environmentMode) {
  if (environment === 'home_soft') {
    if (mode === 'physical' || isAssetRoutingMode(mode)) {
      return { hemi: 0.74, key: 1.52, rim: 0.22, top: 0.64, front: 0.20, warm: 0.18 };
    }
    if (mode === 'basic') {
      return { hemi: 1.32, key: 1.85, rim: 0.36, top: 0.82, front: 0.42, warm: 0.18 };
    }
    return { hemi: 1.70, key: 2.20, rim: 0.55, top: 0.95, front: 0.52, warm: 0.22 };
  }
  return (mode === 'physical' || isAssetRoutingMode(mode))
    ? { hemi: 1.25, key: 2.15, rim: 0.90, top: 0.0, front: 0.0, warm: 0.0 }
    : mode === 'basic'
      ? { hemi: 1.70, key: 2.55, rim: 1.30, top: 0.0, front: 0.0, warm: 0.0 }
      : { hemi: 2.35, key: 3.10, rim: 2.00, top: 0.0, front: 0.0, warm: 0.0 };
}

const initialLightProfile = materialLightProfileForMode(materialMode);
const hemisphereLight = new THREE.HemisphereLight(0xf2f6ff, 0x181615, initialLightProfile.hemi);
scene.add(hemisphereLight);
const keyLightOffset = new THREE.Vector3(4.5, 8, 6);
const keyLight = new THREE.DirectionalLight(0xffffff, initialLightProfile.key);
keyLight.position.copy(keyLightOffset);
scene.add(keyLight);
scene.add(keyLight.target);
const rimLight = new THREE.DirectionalLight(0xc9e8ff, initialLightProfile.rim);
rimLight.position.set(-6, 3, -5);
scene.add(rimLight);
const topFillLight = new THREE.DirectionalLight(0xf7f9ff, initialLightProfile.top);
topFillLight.position.set(0.0, 10.0, -1.5);
scene.add(topFillLight);
const frontFillLight = new THREE.DirectionalLight(0xfffbf3, initialLightProfile.front);
frontFillLight.position.set(0.0, 3.2, 8.5);
scene.add(frontFillLight);
const warmAccentLight = new THREE.DirectionalLight(0xffa24a, initialLightProfile.warm);
warmAccentLight.position.set(6.5, 2.2, -5.0);
scene.add(warmAccentLight);

function groundShadowMapSize() {
  if (renderQuality === 'minimum') return 512;
  if (renderQuality === 'standard') return 1024;
  return 2048;
}

function groundShadowEnabledForPresentation() {
  return groundShadowRequested
    && environmentMode === 'home_soft'
    && materialMode !== 'diagnostic'
    && !materialMode.startsWith('carbon_detail_texture_')
    && !materialMode.startsWith('carbon_mask_texture_')
    && materialMode !== 'decal_alpha'
    && materialMode !== 'decal_luma'
    && materialMode !== 'base_paint_mask';
}

function applyGroundShadowProfile() {
  // 完成Wheel/Tire専用撮影では床と接地影も車体外の描画対象。
  // 通常Viewerには一切影響しない限定条件で遮断する。
  const enabled = !wheelTireInspectionScope && groundShadowEnabledForPresentation();
  renderer.shadowMap.enabled = !wheelTireInspectionScope && groundShadowRequested;
  if (wheelTireInspectionScope) floor.visible = false;
  keyLight.castShadow = enabled;
  // r202：展示用の床材には固有の材質・照明応答を維持する。
  // 別のShadowMaterial受光面で安定した少し強めの接地感を与える。
  floor.receiveShadow = false;
  contactShadowCatcher.receiveShadow = enabled;
  contactShadowCatcher.visible = enabled;
  contactShadowCatcher.material.opacity = Math.min(1, groundShadowStrength * sceneLightingLook().shadow);
  if (!enabled) return;
  const size = groundShadowMapSize();
  keyLight.shadow.mapSize.set(size, size);
  keyLight.shadow.bias = -0.00018;
  keyLight.shadow.normalBias = 0.018;
  keyLight.shadow.radius = 2.2;
}

function configureGroundShadow(bounds) {
  if (!bounds || bounds.isEmpty()) return;
  bounds = displayedVehicleBounds(bounds);  // 車体をひっくり返しているときは回した後の箱（2026-12-07）
  const size = bounds.getSize(new THREE.Vector3());
  const center = bounds.getCenter(new THREE.Vector3());
  const horizontalExtent = Math.max(size.x, size.z, 1.0);
  const shadowExtent = horizontalExtent * 0.88;
  keyLight.position.copy(center).add(keyLightOffset);
  keyLight.target.position.copy(center);
  keyLight.target.updateMatrixWorld(true);
  keyLight.shadow.camera.left = -shadowExtent;
  keyLight.shadow.camera.right = shadowExtent;
  keyLight.shadow.camera.top = shadowExtent;
  keyLight.shadow.camera.bottom = -shadowExtent;
  keyLight.shadow.camera.near = 0.1;
  keyLight.shadow.camera.far = keyLightOffset.length() + Math.max(horizontalExtent, size.y) * 3.0;
  keyLight.shadow.camera.updateProjectionMatrix();
  applyGroundShadowProfile();
  updateCarGroundExtras(bounds);
}

function applyGroundShadowCasterFlags(root) {
  root?.traverse(child => {
    if (!child.isMesh) return;
    const category = meshCategory(child);
    child.castShadow = category !== 'glass' && category !== 'hidden'
      && (!child.userData?.lo4fh6_factory_livery_sticker_shown || child.userData?.lo4PlateSolid === true);
  });
}

function applyLightProfile(mode) {
  const profile = materialLightProfileForMode(mode, environmentMode);
  const lights = sceneLightingLook().lights;
  hemisphereLight.color.setHex(lights.hemi[0]);
  hemisphereLight.groundColor.setHex(lights.hemi[1]);
  hemisphereLight.intensity = profile.hemi * lights.hemi[2];
  for (const [light, name] of [[keyLight, 'key'], [rimLight, 'rim'], [topFillLight, 'top'], [frontFillLight, 'front'],
    [warmAccentLight, 'warm']]) {
    light.color.setHex(lights[name][0]);
    light.intensity = profile[name] * lights[name][1];
  }
  // 照明の色（2026-12-09）。標準では何もしない
  const tint = lightColorLook();
  if (tint) {
    setTintedLightColor(hemisphereLight.color, lights.hemi[0], tint.sky, tint);
    setTintedLightColor(hemisphereLight.groundColor, lights.hemi[1], tint.ground, tint);
    setTintedLightColor(keyLight.color, lights.key[0], tint.sun, tint);
    // 上からの光は空の色、横からの光（縁・前）は地平の色（壁と同じ envSide）
    setTintedLightColor(topFillLight.color, lights.top[0], tint.sky, tint);
    for (const [light, name] of [[rimLight, 'rim'], [frontFillLight, 'front']]) {
      setTintedLightColor(light.color, lights[name][0], tint.envSide, tint);
    }
    warmAccentLight.intensity *= tint.accent;
  }
  applyGroundShadowProfile();
}

const floor = trackObjectResources(new THREE.Mesh(
  new THREE.CircleGeometry(7, 96),
  new THREE.MeshStandardMaterial({ color: 0x11161a, roughness: 0.86, metalness: 0.05 })
));
floor.rotation.x = -Math.PI / 2;
scene.add(floor);

const contactShadowCatcher = trackObjectResources(new THREE.Mesh(
  new THREE.CircleGeometry(7, 96),
  new THREE.ShadowMaterial({
    color: 0x000000,
    opacity: groundShadowStrength,
    transparent: true,
    depthWrite: false,
    toneMapped: false,
  })
));
contactShadowCatcher.rotation.x = -Math.PI / 2;
contactShadowCatcher.position.y = 0.0025;
contactShadowCatcher.renderOrder = 2;
contactShadowCatcher.visible = false;
scene.add(contactShadowCatcher);

// ---- スタジオ（ゲーム）の床（2026-12-23） ----
// ゲームのスタジオの床は暗い艶のある面で、車・ホイール・壁・明かりの帯を鏡のように映す。照明が スタジオ（ゲーム）で
// 部屋の箱があるときだけ、Viewer の床の材質をこの材質に替える（ほかの照明は今までの床のまま）。
// 映す物は 2 つ：
//  (1) 部屋（壁・明かり）：床の点から鏡の向きに進んで部屋の箱に当たる点を、背景と同じ立方体から引く（粗さの分ぼかす）。
//  (2) 車：床で折り返した視点から場面を描いた画像（Reflector と同じ作り。床の面より下は斜めの近い面で切る）。
//      描く間は床・接地の影・背景を消し、何も描かなかった所（α 0）は (1) を見せる。重いので設定で入・切できる。
// 明るさは、見る角度による反射の強さ（Schlick の式。F0 と強さは照明の組の floorMirror）を掛けて床の色に足す。
// 床の材質の映り込み（PMREM）は (1) と重なるので使わない（envMapIntensity 0）。
const floorBaseMaterial = floor.material;
// 床の映り込みは「車体への映り込み」の入・切に関わらず今までどおり（入の値を床だけに渡す）
function keepFloorReflection(shader) {
  if (shader.uniforms.lo4CarReflection) shader.uniforms.lo4CarReflection = {value: {x: 1, y: 0, z: 0, w: 0}};
}
floorBaseMaterial.onBeforeCompile = keepFloorReflection;
floorBaseMaterial.customProgramCacheKey = () => 'lo4fh6-floor-base';
const studioFloorUniforms = {
  lo4MirrorMap: {value: null},
  lo4MirrorMatrix: {value: new THREE.Matrix4()},
  lo4MirrorOn: {value: 0},
  lo4MirrorLod: {value: 1},
  lo4RoomLod: {value: 3},
  lo4FloorF0: {value: 0.04},
  lo4FloorStrength: {value: 1},
  lo4Cube: studioBackdropUniforms.lo4Cube,
  lo4Gain: studioBackdropUniforms.lo4Gain,
  lo4Yaw: studioBackdropUniforms.lo4Yaw,
  lo4Tint: studioBackdropUniforms.lo4Tint,
  lo4RoomMin: studioBackdropUniforms.lo4RoomMin,
  lo4RoomMax: studioBackdropUniforms.lo4RoomMax,
  lo4RoomProbe: studioBackdropUniforms.lo4RoomProbe,
};
const studioFloorMaterial = new THREE.MeshStandardMaterial({color: 0x140d13, roughness: 0.2, metalness: 0,
  envMapIntensity: 0});
trackMaterial(studioFloorMaterial);
studioFloorMaterial.name = 'lo4fh6-studio-floor';
studioFloorMaterial.customProgramCacheKey = () => 'lo4fh6-studio-floor';
studioFloorMaterial.onBeforeCompile = shader => {
  Object.assign(shader.uniforms, studioFloorUniforms);
  keepFloorReflection(shader);
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', `#include <common>
uniform mat4 lo4MirrorMatrix;
varying vec4 vLo4MirrorUv;
varying vec3 vLo4FloorWorld;`)
    .replace('#include <project_vertex>', `#include <project_vertex>
  vec4 lo4FloorWorld = modelMatrix * vec4(transformed, 1.0);
  vLo4FloorWorld = lo4FloorWorld.xyz;
  vLo4MirrorUv = lo4MirrorMatrix * lo4FloorWorld;`);
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', `#include <common>
uniform sampler2D lo4MirrorMap;
uniform float lo4MirrorOn;
uniform float lo4MirrorLod;
uniform float lo4RoomLod;
uniform float lo4FloorF0;
uniform float lo4FloorStrength;
uniform samplerCube lo4Cube;
uniform float lo4Gain;
uniform float lo4Yaw;
uniform vec3 lo4Tint;
uniform vec4 lo4RoomMin;
uniform vec4 lo4RoomMax;
uniform vec3 lo4RoomProbe;
varying vec4 vLo4MirrorUv;
varying vec3 vLo4FloorWorld;
${GAME_CUBE_LOOKUP_GLSL}
${STUDIO_ROOM_DIRECTION_GLSL}`)
    .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
  // 部屋の箱の外の床は描かない（壁の向こうへ床が続いて、背景の壁の下を隠さないように）
  if (any(lessThan(vLo4FloorWorld.xz, lo4RoomMin.xz)) || any(greaterThan(vLo4FloorWorld.xz, lo4RoomMax.xz))) discard;`)
    .replace('#include <opaque_fragment>', `{
  vec3 lo4View = normalize(vLo4FloorWorld - cameraPosition);
  vec3 lo4Mirrored = vec3(lo4View.x, -lo4View.y, lo4View.z);
  vec3 lo4RoomDir = lo4RoomDirection(vLo4FloorWorld, lo4Mirrored, lo4RoomMin, lo4RoomMax, lo4RoomProbe);
  vec3 lo4Room = textureLod(lo4Cube, lo4CubeDirection(lo4RoomDir, lo4Yaw), lo4RoomLod).rgb * lo4Gain * lo4Tint;
  vec4 lo4Car = lo4MirrorOn > 0.5 ? textureLod(lo4MirrorMap, vLo4MirrorUv.xy / vLo4MirrorUv.w, lo4MirrorLod) : vec4(0.0);
  vec3 lo4Seen = lo4Car.rgb + lo4Room * (1.0 - clamp(lo4Car.a, 0.0, 1.0));
  float lo4Facing = clamp(-lo4View.y, 0.0, 1.0);
  float lo4Fresnel = lo4FloorF0 + (1.0 - lo4FloorF0) * pow(1.0 - lo4Facing, 5.0);
  outgoingLight += lo4Seen * lo4Fresnel * lo4FloorStrength;
}
#include <opaque_fragment>`);
};
// 床で折り返した視点の画像（描き先に対する大きさの割合は照明の組の floorMirror.scale。ぼかしは縮小の段で行う）
let studioMirrorScale = 0.5;
const studioMirrorTarget = new THREE.WebGLRenderTarget(2, 2, {type: THREE.HalfFloatType, generateMipmaps: true,
  minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, depthBuffer: true});
studioMirrorTarget.texture.name = 'lo4fh6-studio-floor-mirror';
studioFloorUniforms.lo4MirrorMap.value = studioMirrorTarget.texture;
// 「常に」で視点が動いている間の鏡写しの画像。大きさを切り替えるたびに作り直さないよう、止まっているときの画像と分ける
const studioMirrorMotionTarget = new THREE.WebGLRenderTarget(2, 2, {type: THREE.HalfFloatType, generateMipmaps: true,
  minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, depthBuffer: true});
studioMirrorMotionTarget.texture.name = 'lo4fh6-studio-floor-mirror-motion';
// 動いている間の軽くする値（2026-12-24）：
// - scale：止まっているときの大きさに対する一辺の割合。床のぼかし（lo4MirrorLod）を同じ割合だけ細かい段にして、
//   止まって描き直したときにぼけ方が変わらないようにする
// - smallPart・smallInterior：これより小さい部品・内装の部品（囲む球の直径、m）は描かない。エンジンルームの中も描かない
//   （床からは車体に隠れて見えない）。3960・2872 で、描く部品が約 4 割減る
const STUDIO_MIRROR_MOTION = Object.freeze({scale: 0.6, smallPart: 0.1, smallInterior: 0.4});
let studioMirrorLod = 1;
const studioMirrorCamera = new THREE.PerspectiveCamera();
const studioMirrorState = {
  size: new THREE.Vector2(), normal: new THREE.Vector3(0, 1, 0), floorPoint: new THREE.Vector3(),
  cameraPosition: new THREE.Vector3(), lookAt: new THREE.Vector3(), target: new THREE.Vector3(),
  rotation: new THREE.Matrix4(), plane: new THREE.Plane(), clip: new THREE.Vector4(), q: new THREE.Vector4(),
  clearColor: new THREE.Color(), lastMs: 0, warmTimer: 0,
  // 視点が動いているかを見る控え（前に描いたときの視点の行列・投影・描き先）と、止まった後に描き直す時計
  lastView: new THREE.Matrix4(), lastProjection: new THREE.Matrix4(), lastTarget: undefined, settleTimer: 0, skipped: 0,
  // 描いた回数・最後に描いた時刻・止まった判定が成り立った時刻（試しの道具が読む）
  drawn: 0, lastDrawnAt: 0, stillSince: 0, warming: null, warmMs: 0,
  // 鏡写しのシェーダーの用意が済んだか・そのときのプログラムの数、動いている間に描いた回数・省いた部品の数
  ready: false, programs: 0, motionDrawn: 0, motionSkippedParts: 0,
};
// 視点が止まってから鏡写しを描くまでの待ち（ミリ秒）
const STUDIO_MIRROR_SETTLE_MS = 150;
// 用意が済んだ後にプログラムがこの数より多く増えたら（次の車・ボディキット）、鏡写しのシェーダーを用意し直す
const STUDIO_MIRROR_NEW_PROGRAMS = 8;
// 床の鏡写しの選び方（設定 viewer_studio_floor_mirror。既定は still）。URL の floor-mirror は試しの上書き
const STUDIO_FLOOR_MIRROR_MODES = Object.freeze(['off', 'still', 'always']);
// 入・切だったときの値（真偽、URL の 1／0）は、入＝止まっているとき・切＝切として読む。選べない値は null
function studioFloorMirrorModeOf(value) {
  if (value === true || value === '1') return 'still';
  if (value === false || value === '0') return 'off';
  return STUDIO_FLOOR_MIRROR_MODES.includes(value) ? value : null;
}
const studioFloorMirrorUrlParam = new URLSearchParams(window.location.search).get('floor-mirror');
let studioFloorMirrorMode = studioFloorMirrorModeOf(studioFloorMirrorUrlParam) || 'still';
// 動いている間の鏡写しで描かない部品か（部品ごとに 1 回だけ決める）
const studioMirrorMinorParts = new WeakMap();
function studioMirrorMinorPart(mesh) {
  let minor = studioMirrorMinorParts.get(mesh);
  if (minor === undefined) {
    const entry = String(mesh.userData?.lo4fh6_source_entry || mesh.geometry?.userData?.lo4fh6_source_entry || '')
      .replace(/\\/g, '/').toLowerCase();
    minor = false;
    // 子を持つ部品は、消すと子も消えるので省かない
    if (entry && !mesh.children.length && mesh.geometry) {
      // 大きさは、描くときの見回しで three.js がもう計算している球の直径で決める（頂点を読み直さない）
      if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
      const size = 2 * mesh.geometry.boundingSphere.radius * mesh.matrixWorld.getMaxScaleOnAxis();
      minor = entry.includes('/exterior/engine/') || size < STUDIO_MIRROR_MOTION.smallPart
        || (entry.includes('/interior/') && size < STUDIO_MIRROR_MOTION.smallInterior);
    }
    studioMirrorMinorParts.set(mesh, minor);
  }
  return minor;
}
// 鏡写しで描かない物（床に貼る物と背景。背景の壁は床の (1) で映す）
function studioMirrorHiddenObjects() {
  return [floor, contactShadowCatcher, studioBackdrop, carGroundAo, carLightPool];
}
function renderStudioFloorMirror(drawer, viewCamera) {
  const state = studioMirrorState;
  studioFloorUniforms.lo4MirrorOn.value = 0;
  if (studioFloorMirrorMode === 'off' || floor.material !== studioFloorMaterial || vehicleFlipped || !viewCamera?.isPerspectiveCamera) return;
  const started = performance.now();
  state.floorPoint.set(0, floor.position.y, 0);
  state.cameraPosition.setFromMatrixPosition(viewCamera.matrixWorld);
  if (state.cameraPosition.y <= state.floorPoint.y) return;  // 床の下から見ている
  // 鏡写しは場面をもう 1 回描くので重い（1 回 約 10〜16 ms。2026-12-23 の測り）。「止まっているとき」では、視点が動いている間
  // （回す・寄る・自動回転）は描かず、床は部屋だけを映す（60 FPS を保つ）。「常に」では、動いている間は軽くして描く
  // （STUDIO_MIRROR_MOTION）。どちらも、止まったら少し待って描き直し、車を映す。表示は必要なときだけ描くので、
  // 止まっている間は重さが増えない（ペイントの差し替え・部品の開け閉めなど、止まったまま描き直すときは毎回描く）。
  const current = drawer.getRenderTarget();
  // 動いたかは、前の 1 枚からの視点の動きが見えない程度（STUDIO_MIRROR_STILL）より大きいかで決める。行列の完全な一致で
  // 決めると、視点の動きが少しずつ減っていく作り（OrbitControls の damping）の小さな残りで、止まった後も 1 枚ごとに
  // 少しずつ動き続けて止まった判定が成り立たず、待ちの時計で描くたびに動いた扱いになって、床に車が映るまで約 1 分
  // かかっていた（2026-12-24、3960。待ちのたびに 1 枚描くので、FPS の見張りも約 6 FPS の描画と数えていた）。
  const moved = studioMirrorViewMoved(state.lastView, viewCamera.matrixWorld)
    || !state.lastProjection.equals(viewCamera.projectionMatrix) || state.lastTarget !== current;
  state.lastView.copy(viewCamera.matrixWorld);
  state.lastProjection.copy(viewCamera.projectionMatrix);
  state.lastTarget = current;
  // 「常に」の自動回転は、1 枚の動きが止まった扱いより小さくても（高いリフレッシュレートの画面）動いている扱いにする
  const always = studioFloorMirrorMode === 'always';
  const motion = moved || (always && controls.autoRotate);
  if (motion) {
    if (!always) state.skipped++;
    state.stillSince = 0;
    clearTimeout(state.settleTimer);
    state.settleTimer = setTimeout(() => {
      state.settleTimer = 0;
      if (viewerDisposed) return;
      // 鏡写しのシェーダーを先に用意してから描く（描き先が画面でないので、トーンの写しの無い別のシェーダーになる）
      prepareStudioMirrorPrograms(drawer).then(() => {
        // 待ちの後の 1 枚は、FPS の見張りで続けて描いた間に数えない（止まっていた間を遅い描画と取り違えない）。
        // 次の 1 枚がもう決まっていれば（描くのが遅くて待ちの時計が先に来た）、続けて描いている間なので数える
        if (!animationFrameId) renderFpsMonitor.breakContinuity();
        if (!viewerDisposed) requestRender();
      });
    }, STUDIO_MIRROR_SETTLE_MS);
    if (!always) return;
  }
  // シェーダーの用意の途中は描かない（ここで描くと、用意の終わりを待たずにその場で作って止まる）
  if (state.warming) return;
  // 用意がまだなら、この 1 枚の外で用意を始め、済んだら描く
  if (!state.ready || (drawer.info.programs?.length || 0) > state.programs + STUDIO_MIRROR_NEW_PROGRAMS) {
    state.ready = false;
    if (!state.warmTimer) state.warmTimer = setTimeout(() => {
      state.warmTimer = 0;
      if (!viewerDisposed) void prepareStudioMirrorPrograms(drawer).then(() => { if (!viewerDisposed) requestRender(); });
    }, 0);
    return;
  }
  if (!motion && !state.stillSince) state.stillSince = performance.now();
  // 床で折り返した視点（three.js の Reflector と同じ作り）
  state.rotation.extractRotation(viewCamera.matrixWorld);
  state.lookAt.set(0, 0, -1).applyMatrix4(state.rotation).add(state.cameraPosition);
  const view = studioMirrorCamera.position.copy(state.cameraPosition);
  view.y = 2 * state.floorPoint.y - view.y;
  state.target.copy(state.lookAt);
  state.target.y = 2 * state.floorPoint.y - state.target.y;
  studioMirrorCamera.up.set(0, 1, 0).applyMatrix4(state.rotation);
  studioMirrorCamera.up.y = -studioMirrorCamera.up.y;
  studioMirrorCamera.lookAt(state.target);
  studioMirrorCamera.far = viewCamera.far;
  studioMirrorCamera.near = viewCamera.near;
  studioMirrorCamera.updateMatrixWorld();
  studioMirrorCamera.projectionMatrix.copy(viewCamera.projectionMatrix);
  studioFloorUniforms.lo4MirrorMatrix.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1)
    .multiply(studioMirrorCamera.projectionMatrix).multiply(studioMirrorCamera.matrixWorldInverse);
  // 床の面より下（折り返した世界の床の上）を切る斜めの近い面（Lengyel の方法）
  state.plane.setFromNormalAndCoplanarPoint(state.normal, state.floorPoint).applyMatrix4(studioMirrorCamera.matrixWorldInverse);
  state.clip.set(state.plane.normal.x, state.plane.normal.y, state.plane.normal.z, state.plane.constant);
  const projection = studioMirrorCamera.projectionMatrix.elements;
  state.q.set((Math.sign(state.clip.x) + projection[8]) / projection[0], (Math.sign(state.clip.y) + projection[9]) / projection[5],
    -1, (1 + projection[10]) / projection[14]);
  state.clip.multiplyScalar(2 / state.clip.dot(state.q));
  projection[2] = state.clip.x;
  projection[6] = state.clip.y;
  projection[10] = state.clip.z + 1 - 0.002;
  projection[14] = state.clip.w;
  // 今の描き先の大きさに割合を掛けて描く
  if (current) state.size.set(current.width, current.height);
  else drawer.getDrawingBufferSize(state.size);
  const target = motion ? studioMirrorMotionTarget : studioMirrorTarget;
  const scale = studioMirrorScale * (motion ? STUDIO_MIRROR_MOTION.scale : 1);
  const width = Math.max(2, Math.round(state.size.x * scale));
  const height = Math.max(2, Math.round(state.size.y * scale));
  if (target.width !== width || target.height !== height) target.setSize(width, height);
  studioFloorUniforms.lo4MirrorMap.value = target.texture;
  studioFloorUniforms.lo4MirrorLod.value = Math.max(0, studioMirrorLod + (motion ? Math.log2(STUDIO_MIRROR_MOTION.scale) : 0));
  const hidden = studioMirrorHiddenObjects().filter(object => object.visible);
  if (motion) {
    const common = hidden.length;
    scene.traverseVisible(object => { if (object.isMesh && studioMirrorMinorPart(object)) hidden.push(object); });
    state.motionSkippedParts = hidden.length - common;
  }
  for (const object of hidden) object.visible = false;
  const background = scene.background;
  const shadowAutoUpdate = drawer.shadowMap.autoUpdate;
  const clearAlpha = drawer.getClearAlpha();
  drawer.getClearColor(state.clearColor);
  scene.background = null;
  drawer.shadowMap.autoUpdate = false;
  drawer.setRenderTarget(target);
  drawer.setClearColor(0x000000, 0);
  drawer.clear(true, true, true);
  // 行列は外の描画で更新済みなので、場面の行列の更新はもう 1 回しない
  const matrixAutoUpdate = scene.matrixWorldAutoUpdate;
  scene.matrixWorldAutoUpdate = false;
  drawer.render(scene, studioMirrorCamera);
  scene.matrixWorldAutoUpdate = matrixAutoUpdate;
  drawer.setClearColor(state.clearColor, clearAlpha);
  drawer.shadowMap.autoUpdate = shadowAutoUpdate;
  scene.background = background;
  for (const object of hidden) object.visible = true;
  drawer.setRenderTarget(current);
  studioFloorUniforms.lo4MirrorOn.value = 1;
  state.lastMs = performance.now() - started;
  state.programs = drawer.info.programs?.length || 0;
  if (motion) state.motionDrawn++;
  else state.drawn++;
  state.lastDrawnAt = performance.now();
}
// 鏡写しで使うシェーダーを、描く前に GPU の並列のコンパイル（compileAsync）で用意する。鏡写しは画面でなく描き先の画像へ
// 描くので、three.js は材質ごとにトーンの写しの無い別のシェーダーを作る。用意せずに描くと、初めての鏡写しの 1 枚で
// 全部の材質のシェーダーをその場で作り、約 5〜6 秒止まっていた（2026-12-24、3960）。用意が済んだシェーダーは使い回すので、
// 2 回目からは材質を見回すだけ（数 ms）。ペイントの差し替えで材質が替わったときも、ここで新しい物だけ作る。
function prepareStudioMirrorPrograms(drawer) {
  const state = studioMirrorState;
  if (state.warming) return state.warming;
  if (typeof drawer.compileAsync !== 'function') return Promise.resolve();
  const started = performance.now();
  const previous = drawer.getRenderTarget();
  const hidden = studioMirrorHiddenObjects().filter(object => object.visible);
  let compiling;
  try {
    for (const object of hidden) object.visible = false;
    drawer.setRenderTarget(studioMirrorTarget);
    compiling = drawer.compileAsync(scene, camera);
  } catch (error) {
    compiling = Promise.reject(error);
  } finally {
    drawer.setRenderTarget(previous);
    for (const object of hidden) object.visible = true;
  }
  state.warming = Promise.resolve(compiling).catch(() => false).then(() => {
    state.warmMs = performance.now() - started;
    state.ready = true;
    state.programs = drawer.info.programs?.length || 0;
    state.warming = null;
  });
  return state.warming;
}
// 前の 1 枚の視点（matrixWorld）から動いた量が、1 枚あたり向きの成分 1e-3（約 0.06°）・位置 4 mm を超えたら動いた。
// これ以下のゆっくりした動き（damping の終わりの方）は止まった扱いにして、1 枚ごとに鏡写しを描く（鏡写しは描く 1 枚の
// 視点で作るので、ゆっくり動いていてもずれない）。OrbitControls が描き直しを求める（change を出す）のは位置 1 mm より
// 大きい動きなので、change が止まった後の残りの動きは必ず止まった扱いになる
const STUDIO_MIRROR_STILL = Object.freeze({rotation: 1e-3, position: 4e-3});
function studioMirrorViewMoved(previous, next) {
  const a = previous.elements, b = next.elements;
  for (const index of [0, 1, 2, 4, 5, 6, 8, 9, 10]) {
    if (Math.abs(a[index] - b[index]) > STUDIO_MIRROR_STILL.rotation) return true;
  }
  for (const index of [12, 13, 14]) {
    if (Math.abs(a[index] - b[index]) > STUDIO_MIRROR_STILL.position) return true;
  }
  return false;
}
// 試しの道具が読む床の鏡写しの様子（読むだけ。描き直しを求めない）
window.__lo4fh6StudioMirrorProbe = () => ({
  on: studioFloorUniforms.lo4MirrorOn.value > 0.5, drawn: studioMirrorState.drawn, skipped: studioMirrorState.skipped,
  mode: studioFloorMirrorMode, motionDrawn: studioMirrorState.motionDrawn, motionSkippedParts: studioMirrorState.motionSkippedParts,
  size: [studioFloorUniforms.lo4MirrorMap.value.image?.width, studioFloorUniforms.lo4MirrorMap.value.image?.height],
  lastMs: studioMirrorState.lastMs, lastDrawnAt: studioMirrorState.lastDrawnAt, warmMs: studioMirrorState.warmMs, renderRequests,
  fps: renderHealthLastSample, lowFpsNotice: renderHealthNoticeShown.lowFps,
});
floor.onBeforeRender = (drawer, _scene, viewCamera) => {
  if (floor.material === studioFloorMaterial) renderStudioFloorMirror(drawer, viewCamera);
};
// 床に車を映すの選び方を決め、欄に合わせる（欄はスタジオ（ゲーム）のときだけ選べる）
function applyStudioFloorMirror(mode = studioFloorMirrorMode) {
  studioFloorMirrorMode = studioFloorMirrorModeOf(mode) || studioFloorMirrorMode;
  if (studioFloorMirrorSelect) {
    const studio = environmentChoice() === 'showroom';
    studioFloorMirrorSelect.value = studioFloorMirrorMode;
    studioFloorMirrorSelect.disabled = !studio;
    const label = studioFloorMirrorSelect.closest('label');
    if (label) {
      label.dataset.i18nTitle = studio ? 'lighting.studio_floor_mirror_title' : 'lighting.studio_floor_mirror_studio_only';
      label.title = t(label.dataset.i18nTitle);
    }
  }
  requestRender();
  return studioFloorMirrorMode;
}
// 車体への映り込みの入・切を欄と共有の値に入れて描き直す（床の鏡写しに映る車も同じ材質なのでそろう）
function applyCarReflection(on = carReflectionState.x > 0.5) {
  carReflectionState.x = on || !carReflectionInstalled ? 1 : 0;
  if (carReflectionCheckbox) {
    carReflectionCheckbox.checked = carReflectionState.x > 0.5;
    carReflectionCheckbox.disabled = !carReflectionInstalled;
  }
  requestRender();
  return carReflectionState.x > 0.5;
}
function changeCarReflection() {
  const on = applyCarReflection(carReflectionCheckbox.checked === true);
  saveViewerDisplaySetting('car_reflection', on);
  viewerEvent('car-reflection', '', {on});
}
function changeStudioFloorMirror() {
  const mode = applyStudioFloorMirror(studioFloorMirrorSelect.value);
  saveViewerDisplaySetting('studio_floor_mirror', mode);
  viewerEvent('studio-floor-mirror', '', {mode, ms: Number(studioMirrorState.lastMs.toFixed(2))});
}
// スタジオの床に替える・戻す（applyStudioBackdrop から呼ぶ。look は今の照明の組）
function applyStudioFloor(on, look) {
  const wanted = on ? studioFloorMaterial : floorBaseMaterial;
  if (floor.material !== wanted) floor.material = wanted;
  applyStudioFloorMirror();
  if (!on) return;
  const values = look.floor;
  const mirror = look.environment.floorMirror || {};
  studioFloorMaterial.color.setHex(values.color);
  studioFloorMaterial.roughness = values.roughness;
  studioFloorMaterial.metalness = values.metalness;
  studioFloorMaterial.envMapIntensity = 0;
  studioFloorUniforms.lo4FloorF0.value = mirror.f0 ?? 0.04;
  studioFloorUniforms.lo4FloorStrength.value = mirror.strength ?? 1;
  studioMirrorLod = mirror.mirrorLod ?? 1;
  studioFloorUniforms.lo4RoomLod.value = mirror.roomLod ?? 3;
  studioMirrorScale = mirror.scale ?? 0.5;
}

// ---- 車ごとの接地の陰と、灯火の光（2026-11-29） ----
// 目録の car_lights（Python の car_lights.py）を使う。どちらも床の上に重ねる 1 枚の板で、車の材質・シェーダーは変えない。
// - 接地の陰：原本の Textures/AO/ground_AO（白が陰なし）を、4 輪の中心の真ん中を中心にした 10 m 四方の床に掛ける
//   （画像の上が車の前、左が車の左）。影の地図の影（接地の影）は残して重ねる（陰は車の真下の暗さ、影は光の向きの影）。
// - 灯火の光：Lights.bin・LightPresets.bin のスポットの灯（同じ所の同じ色をまとめ、強い順）を、床の板のシェーダーで
//   足す（光源を場面に足すと、車のすべての材質のシェーダーが作り直しになり、毎画素の計算も増えるため）。数は画質の段で
//   決める（最低 0・標準 4・高 6・ウルトラ 6）。画面の「ライト」が切のとき・床を出さないときは足さない（押した瞬間に変わる）。
const CAR_LIGHT_POOL_MAX = 6;
// 原本の強さ（前照灯 1 つで 1000〜8500）を、この画面の光の強さ（主の光 約 2）に合わせる倍率
const CAR_LIGHT_POOL_SCALE = 0.004;
// 暗い時刻の灯の光の形の明るさの倍率（Xbox の夜の見本の芯の色に合わせた。2026-12-10）
const CAR_LIGHT_POOL_BEAM_SCALE = 0.05;
const CAR_LIGHT_POOL_RADIUS = 13;
// 投影の画像の種類ごとの、暗い時刻の床の光の色の乗数（上の説明。無い種類は 1）
const CAR_LIGHT_PROJECTION_WARM = Object.freeze({halogen: 1.15, led: 1.0});
// 車体の GLB の X は原本（Lights.bin・ground_AO）の向きと逆（左の前照灯の部品が +X にある。前は同じ +Z）
const CAR_LIGHTS_SCENE_X = -1;
const CAR_GROUND_AO_STRENGTH = 0.8;
function carLightPoolLimit() {
  if (renderQuality === 'minimum') return 0;
  if (renderQuality === 'standard') return 4;
  return CAR_LIGHT_POOL_MAX;
}
// 接地の陰と灯火の光の床の板は、同じシェーダーの文（lo4FloorMode で切り替え）にして、プログラムを 1 つにする
// （2026-11-29。文が違うと板ごとに別のプログラムを作っていた）。計算は前の 2 つの文と同じ。
function carFloorOverlayUniforms(mode) {
  return {
    lo4FloorMode: {value: mode},
    lo4AoMap: {value: null},
    lo4AoStrength: {value: 0.0},
    lo4AoCenter: {value: new THREE.Vector2(0, 0)},
    lo4AoSize: {value: 10.0},
    lo4Count: {value: 0},
    lo4Pos: {value: Array.from({length: CAR_LIGHT_POOL_MAX}, () => new THREE.Vector3())},
    lo4Dir: {value: Array.from({length: CAR_LIGHT_POOL_MAX}, () => new THREE.Vector3(0, 0, 1))},
    lo4Color: {value: Array.from({length: CAR_LIGHT_POOL_MAX}, () => new THREE.Vector3())},
    lo4Shape: {value: Array.from({length: CAR_LIGHT_POOL_MAX}, () => new THREE.Vector3(1, 1, 1))},
    // 灯ごとの、暗い時刻の床の光の色合いの強め（投影の画像の種類で決める。CAR_LIGHT_PROJECTION_WARM。2026-12-10）
    lo4Warm: {value: Array.from({length: CAR_LIGHT_POOL_MAX}, () => 1.0)},
    lo4Albedo: {value: new THREE.Color(1, 1, 1)},
    // 暗い時刻の灯の光の形の量（2026-12-10。0 で今までの式、1 で Xbox の夜の見本に合わせた式）
    lo4BeamMix: {value: 0.0},
    // 車の長さ（m。暗い時刻の光の届く距離を、見本と同じく車の長さの比で決める。2026-12-10）
    lo4CarLength: {value: 4.0},
  };
}
const CAR_FLOOR_OVERLAY_VERTEX = `
    varying vec3 vLo4World;
    varying float vLo4Radius;
    void main() {
      vec4 world = modelMatrix * vec4(position, 1.0);
      vLo4World = world.xyz;
      // 板（円）の中心からの距離（床の円の縁で灯の光をやわらかく消すため。2026-12-10）
      vLo4Radius = length(position.xy);
      gl_Position = projectionMatrix * viewMatrix * world;
    }`;
const CAR_FLOOR_OVERLAY_FRAGMENT = `
    #define LO4_POOL_MAX ${CAR_LIGHT_POOL_MAX}
    #define LO4_BEAM_SCALE ${CAR_LIGHT_POOL_BEAM_SCALE.toFixed(4)}
    #define LO4_BEAM_FRINGE 0.15
    uniform int lo4FloorMode;
    uniform sampler2D lo4AoMap;
    uniform float lo4AoStrength;
    uniform vec2 lo4AoCenter;
    uniform float lo4AoSize;
    uniform int lo4Count;
    uniform vec3 lo4Pos[LO4_POOL_MAX];
    uniform vec3 lo4Dir[LO4_POOL_MAX];
    uniform vec3 lo4Color[LO4_POOL_MAX];
    uniform vec3 lo4Shape[LO4_POOL_MAX];
    uniform float lo4Warm[LO4_POOL_MAX];
    uniform vec3 lo4Albedo;
    uniform float lo4BeamMix;
    uniform float lo4CarLength;
    varying vec3 vLo4World;
    varying float vLo4Radius;
    void main() {
      if (lo4FloorMode == 0) {
        // 接地の陰。画像の左（u=0）は原本の車の左（原本の -X、GLB の +X）、上（v=0）は車の前（+Z）
        vec2 uv = vec2(0.5 - (vLo4World.x - lo4AoCenter.x) / lo4AoSize, 0.5 - (vLo4World.z - lo4AoCenter.y) / lo4AoSize);
        if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) discard;
        float ao = texture2D(lo4AoMap, uv).r;
        // 色の変換を通さない（前の文は toneMapped: false。黒に透明度を付けるだけ）
        gl_FragColor = vec4(0.0, 0.0, 0.0, (1.0 - ao) * lo4AoStrength);
        return;
      }
      vec3 sum = vec3(0.0);
      for (int i = 0; i < LO4_POOL_MAX; i++) {
        if (i >= lo4Count) break;
        vec3 toFloor = vLo4World - lo4Pos[i];
        float d = max(length(toFloor), 0.05);
        vec3 l = toFloor / d;
        // スポットの角度（x：届く距離、y：外側の cos、z：内側の cos）。床は上向きなので、光の入る角度は -l.y
        float spot = smoothstep(lo4Shape[i].y, lo4Shape[i].z, dot(l, lo4Dir[i]));
        float window = pow(clamp(1.0 - pow(d / lo4Shape[i].x, 4.0), 0.0, 1.0), 2.0);
        float classic = vLo4Radius <= 7.0 ? spot * window * clamp(-l.y, 0.0, 1.0) / (d * d) : 0.0;
        // 暗い時刻の形（2026-12-10。Xbox の夜の見本（3960、灯が点いた物）：灯のすぐ前は暗く、2 つの扇が先で 1 つに
        // まとまり、車の長さの 2 倍ほどまで同じほどの明るさで届き、縁はやわらかい）。円錐の半分の角の 0.9 倍〜0.45 倍で 0→1、
        // 距離は 6 m を境になだらかに弱め（1/(1+(d/6)^2)）、4.5〜7.5 m で消す（見本はゲームの露出で芯が飽和し、遠くまで
        // ほぼ同じ明るさに見える）。床へ入る角度では弱めない。明るさは LO4_BEAM_SCALE で、芯が白く飽和せず灯の色（暖かい
        // 黄色）が残る程度（見本の芯の色 230,200,165 ほど）にした。
        if (lo4BeamMix > 0.0) {
          float halfAngle = acos(clamp(lo4Shape[i].y, -1.0, 1.0));
          float cone = smoothstep(cos(halfAngle * 0.9), cos(halfAngle * 0.45), dot(l, lo4Dir[i]));
          // 届く距離：見本（3960）では光の先が車の長さの 2 倍ほど。灯から車の長さの 1.4〜2.4 倍で弱める。板の縁（13 m）の手前
          // 11〜12.9 m でも弱める（光が床の円の外へ出る所だけ。床の円の縁では切らない）
          float reach = (1.0 - smoothstep(1.4 * lo4CarLength, 2.4 * lo4CarLength, d))
            * (1.0 - smoothstep(11.0, 12.9, vLo4Radius));
          // 手前の淡い扇（2026-12-10）：見本では、バンパーのすぐ前から主な光の縁まで、左右の灯ごとの細い扇がうっすら（主な光の
          // 1〜2 割）明るい。上下の角度だけを 0.45 倍に縮めて同じ円錐で測る（左右の広がりは主な光と同じ細さのまま、手前の
          // 急な角度まで入る）。前の版は円錐を広げたので、2 つの扇の間が埋まって 1 つの三角に見えた
          vec3 squash = vec3(1.0, 0.45, 1.0);
          float fringe = smoothstep(cos(halfAngle * 0.9), cos(halfAngle * 0.45),
            dot(normalize(l * squash), normalize(lo4Dir[i] * squash))) * LO4_BEAM_FRINGE;
          float beam = max(cone, fringe) * reach * (-l.y > 0.0 ? 1.0 : 0.0) / (1.0 + d * d / 36.0) * LO4_BEAM_SCALE;
          // 色は、その車の灯の色（LightPresets.bin）を、投影の画像の種類ごとの乗数（lo4Warm。CAR_LIGHT_PROJECTION_WARM）で
          // 乗じる。ハロゲンの投影の画像（projectiontexture_halogen_hdr_lite）は、この画面では読めない形（種類 7）だが、
          // 3960（ハロゲン）の Xbox の夜の画像の芯（クリーム〜黄）に、灯の色のまま（1 乗）では白っぽく、1.6 乗では橙〜桃に
          // 寄りすぎたので 1.15 乗にした。LED（色 0.7, 0.8, 1.0）は灯の色のまま。
          vec3 warm = pow(lo4Color[i] / max(max(lo4Color[i].r, lo4Color[i].g), max(lo4Color[i].b, 1e-4)), vec3(lo4Warm[i]))
            * max(max(lo4Color[i].r, lo4Color[i].g), lo4Color[i].b);
          sum += mix(lo4Color[i] * classic, warm * beam, lo4BeamMix);
        } else {
          sum += lo4Color[i] * classic;
        }
      }
      gl_FragColor = vec4(sum * lo4Albedo * 0.31830988618, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`;
const carGroundAoMaterial = new THREE.ShaderMaterial({
  uniforms: carFloorOverlayUniforms(0),
  vertexShader: CAR_FLOOR_OVERLAY_VERTEX,
  fragmentShader: CAR_FLOOR_OVERLAY_FRAGMENT,
  transparent: true,
  depthWrite: false,
});
const carGroundAo = trackObjectResources(new THREE.Mesh(new THREE.PlaneGeometry(10, 10), carGroundAoMaterial));
carGroundAo.rotation.x = -Math.PI / 2;
carGroundAo.renderOrder = 1;
carGroundAo.visible = false;
carGroundAo.name = 'lo4fh6-car-ground-ao';
scene.add(carGroundAo);
const carLightPoolMaterial = new THREE.ShaderMaterial({
  uniforms: carFloorOverlayUniforms(1),
  vertexShader: CAR_FLOOR_OVERLAY_VERTEX,
  fragmentShader: CAR_FLOOR_OVERLAY_FRAGMENT,
  transparent: true,
  blending: THREE.AdditiveBlending,
  depthWrite: false,
  // 床から 2 mm 上の板なので、視点を大きく引くと奥行きの細かさが足りず、床と奥行きを取り合って黒い筋が出た（2026-12-10）。
  // 奥行きを少し手前へずらして床より前に描く
  polygonOffset: true,
  polygonOffsetFactor: -1,
  polygonOffsetUnits: -4,
});
// 板は床の円（半径 7 m）より広い 13 m。今までの式は床の円の中だけで描き（標準・昼・夕方の見た目は今までと同じ）、暗い時刻の
// 見本の形の光だけが、灯の当たる所で床の円の外まで届く（2026-12-10。円の縁で光が切れて短く見えた）
const carLightPool = trackObjectResources(new THREE.Mesh(new THREE.CircleGeometry(CAR_LIGHT_POOL_RADIUS, 128), carLightPoolMaterial));
carLightPool.rotation.x = -Math.PI / 2;
carLightPool.renderOrder = 3;
carLightPool.visible = false;
carLightPool.name = 'lo4fh6-car-light-pool';
scene.add(carLightPool);
let carGroundAoFile = '';
let carGroundAoTexture = null;
let carLightPoolSources = [];
carGroundAo.onBeforeRender = () => {
  const shown = !vehicleFlipped && floor.visible && Boolean(carGroundAoTexture) && groundShadowEnabledForPresentation();
  carGroundAoMaterial.uniforms.lo4AoStrength.value = shown ? CAR_GROUND_AO_STRENGTH * sceneLightingLook().shadow : 0.0;
};
carLightPool.onBeforeRender = () => {
  const count = !vehicleFlipped && floor.visible && lampLightsOn ? Math.min(carLightPoolLimit(), carLightPoolSources.length) : 0;
  carLightPoolMaterial.uniforms.lo4Count.value = count;
  // 照明の色ごとの灯の明るさ（lampLightBoost）を床の色に掛けて渡す（床へ落ちる光＝光×床の色なので同じ）。
  // 暗い時刻（2026-12-09）は、灯が当たる所の床の色を、展示の暗い艶のある床の色から、路面ほどの灰（CAR_LIGHT_POOL_NIGHT_ALBEDO）
  // へ光の輪と同じ量（lampGlowAmount）で寄せる。床の色はふだん、映り込みを見せるためにとても暗くしてあり（0.022）、そのままでは
  // 夜でも灯の光が床に見えなかった。標準・昼・夕方は量が 0 で今までと同じ（床そのものの色は変えないので、灯が当たらない所は
  // どの時刻も同じ）。
  carLightPoolMaterial.uniforms.lo4Albedo.value.copy(floor.material.color)
    .lerp(CAR_LIGHT_POOL_NIGHT_ALBEDO, lampGlowAmount()).multiplyScalar(lampLightBoost());
  // 暗い時刻は、光の形を Xbox の夜の見本に合わせた式へ寄せる（標準・昼・夕方は 0 で今までの式のまま）
  carLightPoolMaterial.uniforms.lo4BeamMix.value = lampGlowAmount();
  // リトラクタブルのライト（2026-12-10）：前照灯の灯は、ライトの開け閉めの開き具合だけ床へ光を落とす（閉じていれば 0）
  const headOpen = headLampOpenFactor();
  carLightPoolSources.forEach((row, index) => {
    if (index >= count) return;
    const scale = Array.isArray(row.parts) && row.parts.includes('head') ? headOpen : 1;
    carLightPoolMaterial.uniforms.lo4Color.value[index].copy(row.lo4BaseColor || new THREE.Vector3()).multiplyScalar(scale);
  });
};

// リトラクタブルのライト（2026-12-10）：開け閉めの部品に前照灯（記録の部品の名前 headlightL・headlightR 等）があれば、その
// 開き具合（0＝閉じた・1＝開いた。いちばん閉じている物）を返す。無ければ 1。ゲームでは、閉じたリトラクタブルのライトは
// 点いていない（点けると上がる）ので、床の光・光の輪・レンズの光りに掛ける。開け閉めの記録と進みは読むだけ。
let lastHeadLampOpenFactor = 1;
function headLampOpenFactor() {
  const heads = openParts?.parts?.filter(part => /^headlight/i.test(String(part.key || ''))) || [];
  if (!heads.length) return 1;
  return Math.min(...heads.map(part => openPartProgress(part.key)));
}
// 暗い時刻に、灯が当たる所の床の色（路面の灰。直線の値）
const CAR_LIGHT_POOL_NIGHT_ALBEDO = new THREE.Color(0.12, 0.12, 0.12);

// ---- 灯の光の輪（2026-12-09） ----
// 原本の LightPresets.bin の光の輪の値（car_lights.py の glows：位置・向き・色・大きさ（m）・明るさ・灯の向きから見た角度の
// 弱まり）で、点いている前照灯・尾灯の前に、足し合わせで光る丸い板（Sprite）を置く。車の材質・シェーダーは変えない
// （板の材質だけ。数は 16 まで）。量は lampGlowAmount（標準・昼・夕方は 0 で出さない。昼のガレージの Xbox の画像に輪が
// 見えないため）。明るさ＝明るさ×色×（主の輪の明るさ×角度の弱まり＋外の輪の明るさ×角度の弱まり）×量×
// CAR_LAMP_GLOW_SCALE。角度は、灯の向きと、灯から視点への向きの間の角度で、輪ごとに始め〜終わりで 1→0。原本の値では、
// 前照灯の多く（明るさ 1.1・主の輪 5）は輪がはっきり出て、尾灯（1.5・主の輪 0.01）はほとんど出ない。車の部品に隠れる所は奥行きで隠す
// （灯の前 CAR_LAMP_GLOW_LIFT m に置く）。画面の「ライト」が切・車体をひっくり返したとき・タイヤとホイールだけの撮影では出さない。
const CAR_LAMP_GLOW_MAX = 16;
// 明るさの倍率（夜の 3960 の前照灯（1.1×5）の輪の芯が 0.8 ほど＝灯の 2 倍ほどの広さで白く光る程度に合わせた）
const CAR_LAMP_GLOW_SCALE = 0.15;
const CAR_LAMP_GLOW_LIFT = 0.06;
const carLampGlows = new THREE.Group();
carLampGlows.name = 'lo4fh6-car-lamp-glows';
carLampGlows.visible = false;
scene.add(carLampGlows);
let carLampGlowTexture = null;
function lampGlowTexture() {
  if (carLampGlowTexture) return carLampGlowTexture;
  const size = 64;
  const canvas2d = document.createElement('canvas');
  canvas2d.width = canvas2d.height = size;
  const context = canvas2d.getContext('2d');
  const gradient = context.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  // 中心が強く、外へなだらかに弱まる（光の輪の芯と裾）
  for (const [stop, alpha] of [[0, 1], [0.08, 0.75], [0.25, 0.28], [0.5, 0.08], [0.75, 0.02], [1, 0]]) {
    gradient.addColorStop(stop, `rgba(255,255,255,${alpha})`);
  }
  context.fillStyle = gradient;
  context.fillRect(0, 0, size, size);
  carLampGlowTexture = trackTexture(new THREE.CanvasTexture(canvas2d));
  carLampGlowTexture.colorSpace = THREE.SRGBColorSpace;
  return carLampGlowTexture;
}
function lampGlowFalloff(angle, start, end) {
  if (!(end > start)) return angle <= start ? 1 : 0;
  return 1 - THREE.MathUtils.smoothstep(angle, start, end);
}
const lampGlowToCamera = new THREE.Vector3();
// 光の輪の量：(gain−1)÷(夜の gain−1)。0〜1
function lampGlowAmount() {
  const gain = lightColorLook()?.gain ?? 1;
  return THREE.MathUtils.clamp((gain - 1) / (LIGHT_COLOR_LOOKS.night.gain - 1), 0, 1);
}
function updateCarLampGlows(rows) {
  for (const child of [...carLampGlows.children]) {
    carLampGlows.remove(child);
    child.material.dispose();
  }
  const list = Array.isArray(rows) ? rows.filter(row => [row?.position, row?.direction, row?.color].every(
    v => Array.isArray(v) && v.length === 3 && v.every(n => Number.isFinite(Number(n))))
    && Number(row.size) > 0 && Number(row.brightness) > 0).slice(0, CAR_LAMP_GLOW_MAX) : [];
  for (const row of list) {
    const material = new THREE.SpriteMaterial({map: lampGlowTexture(), color: 0x000000, blending: THREE.AdditiveBlending,
      depthWrite: false, depthTest: true, transparent: true, fog: false});
    const sprite = new THREE.Sprite(material);
    const [px, py, pz] = row.position.map(Number);
    const direction = new THREE.Vector3(...row.direction.map(Number)).setX(Number(row.direction[0]) * CAR_LIGHTS_SCENE_X).normalize();
    sprite.position.set(px * CAR_LIGHTS_SCENE_X, py, pz).addScaledVector(direction, CAR_LAMP_GLOW_LIFT);
    sprite.scale.setScalar(Number(row.size) * 2);
    sprite.renderOrder = 3;
    const base = new THREE.Color(...row.color.map(Number)).multiplyScalar(Number(row.brightness));
    const [primary, start, end] = Array.isArray(row.primary) ? row.primary.map(Number) : [0, 0, 90];
    const [secondary, secondStart, secondEnd] = Array.isArray(row.secondary) ? row.secondary.map(Number) : [0, 0, 0];
    sprite.onBeforeRender = (_renderer, _scene, viewCamera) => {
      lampGlowToCamera.copy(viewCamera.position).sub(sprite.position).normalize();
      const angle = THREE.MathUtils.radToDeg(Math.acos(THREE.MathUtils.clamp(lampGlowToCamera.dot(direction), -1, 1)));
      const shape = (primary || 0) * lampGlowFalloff(angle, start, end)
        + (secondary || 0) * lampGlowFalloff(angle, secondStart, secondEnd);
      // 前照灯の光の輪は、リトラクタブルのライトの開き具合を掛ける（閉じていれば出さない）
      const open = row.part === 'head' ? headLampOpenFactor() : 1;
      material.color.copy(base).multiplyScalar(shape * CAR_LAMP_GLOW_SCALE * lampGlowAmount() * open);
    };
    carLampGlows.add(sprite);
  }
  return list.length;
}
function carLampGlowsShown() {
  return carLampGlows.children.length > 0 && lampLightsOn && !vehicleFlipped && !wheelTireInspectionScope
    && lampGlowAmount() > 0;
}

// ---- 見えるガレージの壁（2026-12-07） ----
// 照明の欄の「ガレージの壁を表示」。Xbox風 の映り込みの部屋（createStudioEnvironment の basePanels: false の道）と同じ面
// （GARAGE_REFLECTION_WALLS の壁・オレンジの帯・天井の明かり）と部屋の箱（ROOM の大きさ・room の色）を、同じ形・色・明るさ
// （MeshBasicMaterial、色×明るさの倍率）で場面に置く。見えている壁と、車に映っている壁がそろう。
// - 床に置く面（床と床のスポットの光）は置かない。見える床は Viewer の床で、部屋の広さまで同じ材質の床を足す。
// - 面はどれも内向きの片面。視点が部屋の外に出ても、視点と車の間の面は裏から見るので描かれず、車を隠さない。
// - 映り込みの部屋は床 y=GARAGE_FLOOR_Y で作ってあるので、見える部屋は今の床の高さに合わせて上下に動かす（差は数 cm）。
// - 視点は壁と天井の明かりの内側に留める（keepCameraInGarage）。ただし「斜め」・6 方向で車全体が入る距離（frameModel が
//   決めた距離）までは許す（長い車の横から見る視点は壁の外になるが、上のとおり手前の壁は描かれない）。
// - ほかの照明（ゲーム風・スタジオ風）は出さない。その映り込みは部屋でなく照明の板（白い板）なので、ガレージの壁を
//   見せると、車に映る物と周りの物が食い違う。
// FH6 の原本では、ガレージは場所の形（media/tracks/homespace02 の GeoChunk）で、空の画像（hdrskies/Forte_Garage_01）は
// 青い空の階調だけだった（2026-12-07 に調べた）。形・色の根拠は、映り込みの部屋と同じ Xbox の見本の画像。
const GARAGE_ROOM_SIZE = Object.freeze([18, 10, 24]);
// 壁の内側の半分の幅（x・z）と、天井の明かりの高さ（GARAGE_REFLECTION_WALLS から求める）
const GARAGE_INNER = (() => {
  let x = Infinity, z = Infinity, top = Infinity;
  for (const [, , , , [px, py, pz], [rx, ry]] of GARAGE_REFLECTION_WALLS) {
    if (Math.abs(rx) > 1e-6) {
      if (rx > 0) top = Math.min(top, py);
      continue;
    }
    if (Math.abs(Math.abs(ry) - Math.PI / 2) < 1e-6) x = Math.min(x, Math.abs(px));
    else z = Math.min(z, Math.abs(pz));
  }
  return Object.freeze({x, z, top});
})();
const GARAGE_CAMERA_MARGIN = 0.35;
const garageRoom = new THREE.Group();
garageRoom.name = 'lo4fh6-garage-room';
garageRoom.visible = false;
scene.add(garageRoom);
// 入・切。URL の garage-walls（1／0）は試しの上書きで、あれば保存した値より先に使う
const garageWallsUrlParam = new URLSearchParams(window.location.search).get('garage-walls');
let garageWallsOn = garageWallsUrlParam === '1';
// frameModel が決めた視点の距離（壁の外でも、ここまでは許す）
let garageFramedDistance = 0;

function buildGarageRoom() {
  const look = SCENE_LIGHTING_LOOKS.xbox.environment;
  // 部屋の箱は面ごと（+x, -x, 天井, 床, +z, -z）の材質にする。照明の色（2026-12-09）で天井・壁・床に別の色を掛けるため
  // （標準では 6 つとも同じ色で、今までと同じ見た目）
  const room = new THREE.Mesh(new THREE.BoxGeometry(...GARAGE_ROOM_SIZE),
    [0, 0, 1, -1, 0, 0].map(() => new THREE.MeshBasicMaterial({color: look.room, side: THREE.BackSide})));
  room.name = 'lo4fh6-garage-room-box';
  room.userData.lo4BaseColor = new THREE.Color(look.room);
  garageRoom.add(room);
  for (const [width, height, color, gain, position, rotation] of look.walls) {
    if (rotation[0] < -1e-6) continue;  // 床に置く面（Viewer の床を使う）
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(width, height),
      new THREE.MeshBasicMaterial({color: new THREE.Color(color).multiplyScalar(gain)}));
    wall.position.set(...position);
    wall.rotation.set(...rotation);
    wall.userData.lo4BaseColor = wall.material.color.clone();
    wall.userData.lo4LightColorFace = [rotation, position[1]];
    garageRoom.add(wall);
  }
  // 部屋の広さの床（Viewer の床と同じ材質を共有する。円い床より少し下）
  const garageFloor = new THREE.Mesh(new THREE.PlaneGeometry(GARAGE_ROOM_SIZE[0], GARAGE_ROOM_SIZE[2]), floorBaseMaterial);
  garageFloor.name = 'lo4fh6-garage-floor';
  garageFloor.rotation.x = -Math.PI / 2;
  garageFloor.position.y = GARAGE_FLOOR_Y - 0.004;
  garageRoom.add(garageFloor);
  garageRoom.traverse(child => {
    child.castShadow = false;
    child.receiveShadow = false;
  });
  trackObjectResources(garageRoom);
}

// ガレージの見える部屋の色に、照明の色（2026-12-09）を映り込みの部屋と同じ形で掛ける（標準では元の色に戻す）
function applyGarageRoomLightColor() {
  const tint = lightColorLook();
  for (const child of garageRoom.children) {
    const base = child.userData.lo4BaseColor;
    if (!base) continue;
    if (Array.isArray(child.material)) {
      child.material.forEach((material, face) => {
        const normalY = face === 2 || face === 3 ? 1 : 0;
        const surface = lightColorSurfaceTint(tint, normalY, face === 3 ? -1 : 1);
        material.color.copy(base);
        if (surface) material.color.multiply(surface);
      });
    } else {
      const [rotation, positionY] = child.userData.lo4LightColorFace;
      const surface = lightColorPlaneTint(tint, rotation, positionY);
      child.material.color.copy(base);
      if (surface) child.material.color.multiply(surface);
    }
  }
}

function garageRoomShown() {
  return garageWallsOn && environmentChoice() === 'xbox' && !wheelTireInspectionScope;
}

// 入・切と照明に合わせて、壁を出す・欄を押せるかを決める（照明を替えたときも呼ぶ）
function applyGarageWalls() {
  const shown = garageRoomShown();
  if (shown && !garageRoom.children.length) buildGarageRoom();
  if (shown) applyGarageRoomLightColor();
  garageRoom.visible = shown;
  garageRoom.position.y = floor.position.y - GARAGE_FLOOR_Y;
  if (garageWallsCheckbox) {
    const xbox = environmentChoice() === 'xbox';
    garageWallsCheckbox.checked = garageWallsOn;
    garageWallsCheckbox.disabled = !xbox;
    // 題（title）は言語を替えても合うよう、言葉の鍵ごと替える
    const label = garageWallsCheckbox.closest('label');
    if (label) {
      label.dataset.i18nTitle = xbox ? 'lighting.garage_walls_title' : 'lighting.garage_walls_xbox_only';
      label.title = t(label.dataset.i18nTitle);
    }
  }
  if (shown) keepCameraInGarage();
  requestRender();
  return shown;
}

function changeGarageWalls() {
  garageWallsOn = garageWallsCheckbox.checked === true;
  const shown = applyGarageWalls();
  saveViewerDisplaySetting('garage_walls', garageWallsOn);
  viewerEvent('garage-walls', '', {on: garageWallsOn, shown, inner: GARAGE_INNER, lift: garageRoom.position.y});
}

const garageCameraBox = new THREE.Box3();
const garageCameraRay = new THREE.Ray();
const garageCameraHit = new THREE.Vector3();
// 視点を壁・天井の明かりの内側に留める（描く前に毎回）。注視点が部屋の外なら何もしない。
function keepCameraInGarage() {
  if (!garageRoom.visible) return false;
  const lift = floor.position.y - GARAGE_FLOOR_Y;
  garageRoom.position.y = lift;
  const margin = GARAGE_CAMERA_MARGIN;
  garageCameraBox.min.set(-GARAGE_INNER.x + margin, lift - GARAGE_ROOM_SIZE[1] / 2 + margin, -GARAGE_INNER.z + margin);
  garageCameraBox.max.set(GARAGE_INNER.x - margin, lift + GARAGE_INNER.top - margin, GARAGE_INNER.z - margin);
  const target = controls.target;
  if (!garageCameraBox.containsPoint(target)) return false;
  const distance = camera.position.distanceTo(target);
  if (distance < 1e-6) return false;
  garageCameraRay.origin.copy(target);
  garageCameraRay.direction.subVectors(camera.position, target).divideScalar(distance);
  if (!garageCameraRay.intersectBox(garageCameraBox, garageCameraHit)) return false;
  const limit = Math.max(garageCameraHit.distanceTo(target), garageFramedDistance);
  if (distance <= limit + 1e-6) return false;
  camera.position.copy(target).addScaledVector(garageCameraRay.direction, limit);
  return true;
}

// ---- 車体をひっくり返す（2026-12-07） ----
// 照明の欄の「車体をひっくり返す」。下回りを見るため、車を前後の軸（z）で 180° 回し、屋根（見えている部品の一番上）を
// 今の床に着ける（床・壁・光は動かさない。上からの光が下回りに当たる）。
// 描き方：車は動かさず、描く間だけ（場面の onBeforeRender で掛け、onAfterRender で外す）車の外の物（光・床・影の受け・
// ガレージの壁）とカメラに同じ行列 F を掛け、映り込み（scene.environmentRotation）も z で 180° 回す。F は 2 回掛けると元に
// 戻る（F＝F の逆）ので、写る絵は「車に F を掛けた」のと同じになる。車を回すと、ペイントの模様の貼り方（lo4SampleLivery）・
// ラメ・ホイールの切り欠きなど世界の座標を使うシェーダーが、回した座標で引いてしまい模様が消えた（2026-12-07 の撮影）ため。
// ホイールの合わせ・ボディキットのずらし・ランプの箱など、車の世界の座標で計算する処理も、回していない車のまま見る。
// 視点の合わせ（frameModel）と接地の影（configureGroundShadow）は、回した後の箱（displayedVehicleBounds）を使う。
// 車ごとの接地の陰（ground_AO）と灯火の床の光は、車の下・前に置く物なので、ひっくり返したときは出さない。
// 覚えない。同じ車の次のペイントへの入れ替えでは保ち、別の車では戻す（swapPaint）。同じページの読み直し（ボディキット等）では
// 引き継ぐ。URL の flip=1 は試し用。
const VEHICLE_FLIP_FLOOR_GAP = 0.004;
let vehicleFlipped = new URLSearchParams(window.location.search).get('flip') === '1'
  || pendingReloadState?.flipped === true;
const vehicleFlipMatrix = new THREE.Matrix4();
let vehicleFlipKey = null;
let vehicleFlipTop = null;
const vehicleFlipSaved = [];
let vehicleFlipCameraSaved = null;
let vehicleFlipEnvironmentSaved = null;
// F の回す部分だけ（z で 180°）
const VEHICLE_FLIP_ROTATION = new THREE.Matrix4().set(-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1);
const vehicleFlipBox = new THREE.Box3();

// 回していない車の、見えている部品の一番上の高さ（部品・根の visible を見る。根の visible は描く組の切り替えなので見ない）
function vehicleVisibleTopY(root) {
  if (!root) return null;
  let top = -Infinity;
  root.updateMatrixWorld(true);
  root.traverse(mesh => {
    if (!mesh.isMesh || !mesh.geometry) return;
    for (let node = mesh; node && node !== root; node = node.parent) if (node.visible === false) return;
    if (meshCategory(mesh) === 'hidden') return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    if (!mesh.geometry.boundingBox) return;
    top = Math.max(top, vehicleFlipBox.copy(mesh.geometry.boundingBox).applyMatrix4(mesh.matrixWorld).max.y);
  });
  return Number.isFinite(top) ? top : null;
}

// 回す行列：x は車の真ん中で折り返し、y は一番上が床＋隙間に来るように。z（前後）はそのまま。
function updateVehicleFlipMatrix() {
  if (!model || !modelBounds || modelBounds.isEmpty()) return false;
  const key = [model, modelBounds, floor.position.y];
  if (!vehicleFlipKey || key.some((value, index) => value !== vehicleFlipKey[index])) {
    vehicleFlipKey = key;
    vehicleFlipTop = vehicleVisibleTopY(model) ?? modelBounds.max.y;
  }
  const centerX = (modelBounds.min.x + modelBounds.max.x) * 0.5;
  const lift = floor.position.y + VEHICLE_FLIP_FLOOR_GAP + vehicleFlipTop;
  vehicleFlipMatrix.set(-1, 0, 0, 2 * centerX, 0, -1, 0, lift, 0, 0, 1, 0, 0, 0, 0, 1);
  return true;
}

// 画面に出している車の箱（ひっくり返しているときは回した後の箱）
function displayedVehicleBounds(bounds) {
  if (!vehicleFlipped || !bounds || bounds.isEmpty() || !updateVehicleFlipMatrix()) return bounds;
  return bounds.clone().applyMatrix4(vehicleFlipMatrix);
}

// 描く間だけ掛けた行列を外す（掛けていなければ何もしない）
function restoreVehicleFlipAfterRender() {
  while (vehicleFlipSaved.length) {
    const [object, autoUpdate, matrix] = vehicleFlipSaved.pop();
    object.matrix.copy(matrix);
    object.matrixAutoUpdate = autoUpdate;
    object.updateMatrixWorld(true);
  }
  if (vehicleFlipCameraSaved) {
    const [cameraObject, world, inverse] = vehicleFlipCameraSaved;
    cameraObject.matrixWorld.copy(world);
    cameraObject.matrixWorldInverse.copy(inverse);
    vehicleFlipCameraSaved = null;
  }
  if (vehicleFlipEnvironmentSaved) {
    scene.environmentRotation.copy(vehicleFlipEnvironmentSaved);
    vehicleFlipEnvironmentSaved = null;
  }
}

// 車の外の物とカメラに F を掛ける（renderer.render の中、行列を更新した後・描く前に呼ばれる）
function applyVehicleFlipForRender(_renderer, _scene, renderCamera) {
  restoreVehicleFlipAfterRender();
  if (!vehicleFlipped || !updateVehicleFlipMatrix()) return;
  const roots = new Set(variantRoots.values());
  for (const child of scene.children) {
    if (roots.has(child)) continue;
    vehicleFlipSaved.push([child, child.matrixAutoUpdate, child.matrix.clone()]);
    child.matrixAutoUpdate = false;
    // 半球の光は位置を向きとして使うので、回すだけ（ずらさない）
    child.matrix.premultiply(child.isHemisphereLight ? VEHICLE_FLIP_ROTATION : vehicleFlipMatrix);
    child.updateMatrixWorld(true);
  }
  if (renderCamera?.isCamera) {
    vehicleFlipCameraSaved = [renderCamera, renderCamera.matrixWorld.clone(), renderCamera.matrixWorldInverse.clone()];
    renderCamera.matrixWorld.premultiply(vehicleFlipMatrix);
    renderCamera.matrixWorldInverse.copy(renderCamera.matrixWorld).invert();
  }
  vehicleFlipEnvironmentSaved = scene.environmentRotation.clone();
  scene.environmentRotation.z += Math.PI;
}
scene.onBeforeRender = applyVehicleFlipForRender;
scene.onAfterRender = restoreVehicleFlipAfterRender;

function applyVehicleFlip(on) {
  vehicleFlipped = on === true;
  if (flipVehicleCheckbox) flipVehicleCheckbox.checked = vehicleFlipped;
  // 開いている部品はすぐ閉じ、ひっくり返している間は開け閉めのボタンを押せなくする（2026-12-07）。一番上の高さは
  // 閉じた車で求めるため（開けた部品があると床に埋まる・浮く）
  if (vehicleFlipped) closeOpenPartsNow();
  updateOpenPartsControls();
  if (modelBounds && !modelBounds.isEmpty()) {
    configureGroundShadow(modelBounds);
    // 今選んでいる視点（斜め・前・後…）で合わせ直す。選んでいなければ「斜め」。運転席の視点のときは外の「斜め」へ戻る
    // （frameCameraView が運転席を抜ける。ひっくり返している間は運転席を出さない：currentDriverViewEstimate）
    frameCameraView(viewButtons.find(button => button.classList.contains('active'))?.dataset?.view || 'home');
  }
  // 運転席のボタンの押せる・押せない（ひっくり返しの間は押せない）を合わせる
  updateDriverViewButtons();
  requestRender();
  return vehicleFlipped;
}

function changeVehicleFlip() {
  const on = applyVehicleFlip(flipVehicleCheckbox.checked === true);
  viewerEvent('flip-vehicle', '', {on, top: vehicleFlipTop, floorY: floor.position.y,
    bounds: displayedVehicleBounds(modelBounds)?.min?.toArray?.()});
}

// ── 開く部品の開け閉め（2026-12-07、ページの段） ──
// 記録は契約の open_parts（データの段 #230、tools/livery/open_parts.py）。計算は open-parts.mjs。
// - 動く部品のメッシュは、原本の動きの曲線（curve_glb）で、ゲームと同じ時間（記録の duration_seconds。だいたい 1 秒）で
//   蝶番の周りに回す。メッシュの行列（matrix）を変えるだけで、形・材質は変えない。
// - ペイントの模様・ラメ・ホイールの切り欠きは、閉じた姿勢の座標で引く（模様が開けたドアの上を滑らないように）。
//   塗装のシェーダーは、頂点の属性 lo4OpenPart（動く骨ごとの番号。動かないメッシュは 0）で、下の
//   lo4OpenPartClosed（開いた姿勢 → 閉じた姿勢の行列。番号 0・1 は単位）を引き、世界の座標をこの行列で閉じた姿勢へ
//   戻してから投影する。材質は多くのメッシュで共有するので、メッシュごとの uniform でなく頂点の属性で見分ける。
// - 開けている間は隠す物：掛ける順を確かめていない骨（confirmed が false。支柱・ダンパー・ワイパーなど。開くと外れて
//   見えるため）。支柱のうち、塊の値で相手の骨（もう一端の付け先）を指し続ける物は、記録の版 8 から確かめた物
//   （confirmed_by: aim）になり、ふたと一緒に伸び縮みして見える（2026-12-09）。位置だけが動く部品は記録の曲線どおり
//   動かし、2 m より遠くへ動く物（ゲームでは外す・しまう動き。画面の外へ持ち上げる・床の下へ移す）は開ききったら隠す
//   （2026-12-07 の 2 回目。以前は位置だけ動く部品を開け始めにすぐ隠し、動かずに消えて見えた。スライドドアも消えていた）。
// - 2 つの部品の動きが重なる骨（記録の bone_stack。3616 のトランクのふたに載るウイング）は、内側の部品（ウイング）の
//   動きを先に、外側の部品（ふた）の動きを後に掛ける（open-parts.mjs の openPartLayersMatrix。2026-12-09）。
// - 陰：床の影（影の地図）は描くたびに今の姿で作り直すので、開けた部品の影も床に出る。部品の陰の画像（Carbin の
//   AOMapInfo）はゲームも同じ画像を開けた姿で使うので、開けた部品でもそのまま使う（2026-12-09 の調べ。変更記録
//   RENDER-CLAUDE-OPEN-PARTS-MORE-20261209.json）。
// - 開けた状態は覚えない（開くたびに閉じた姿勢から）。理由：開け閉めは見るための一時の操作で、次に開いたときの
//   見た目・縮小画像・撮影を、いつも閉じた姿勢（main と同じ）にそろえるため。同じ車の次のペイントへの入れ替えでは
//   今の開け閉めを保ち、別の車・ページの読み直し（ボディキットの切り替え等）では閉じた姿勢に戻す。
// - ひっくり返している間は開け閉めしない（全部閉じて、ボタンを押せなくする）。ひっくり返しは車の見えている部品の
//   一番上を床に着けるので、開けた部品があると床に埋まる・浮くため。
// - 6 方向の保存は、閉じた姿勢で撮る（全体の枠は閉じた車で決めているので、開けた部品が枠の外に出るのを避ける）。
//   撮り終えたら今の開け閉めに戻す。今の視点の保存（JPEG・PNG）は見えているまま。
const OPEN_PART_CLOSED_UNIFORM = {value: Array.from({length: OPEN_PART_SLOT_COUNT}, () => new THREE.Matrix4())};
// 塗装のシェーダーの頂点の段に入れる宣言（属性の無いメッシュは 0 を読み、番号 0 は単位の行列）
const OPEN_PART_VERTEX_DECLARATIONS = `attribute float lo4OpenPart;
      uniform mat4 lo4OpenPartClosed[${OPEN_PART_SLOT_COUNT}];
      mat4 lo4OpenPartClosedMatrix() {
        return lo4OpenPartClosed[int(clamp(lo4OpenPart, 0.0, ${OPEN_PART_SLOT_COUNT - 1}.0) + 0.5)];
      }`;
let openPartsContract = undefined;
let openParts = normalizeOpenParts(null);
let openPartsCarKey = '';
// 部品ごとの進み（0＝閉じた・1＝開いた）と目標
const openPartState = new Map();
// 結んだメッシュ（部品の組ごと）：{root, mesh, part, bone, layers, hiddenWhenOpen, slot, closedMatrix}
// layers は重ねる動き（2 つの部品の動きが重なる骨。2026-12-09）。重ならないメッシュは [part・bone の 1 つ]。
// hiddenWhenOpen は、どの層も確かめていない骨（開けている間は隠すだけで動かさない）
let openPartMeshes = [];
const openPartBoundRoots = new Set();
// 動く骨ごとの番号（`部品\u0000骨`）
const openPartSlots = new Map();
let openPartsPoseDirty = false;
let openPartsLastTimestamp = null;
// 6 方向の保存の間は、閉じた姿勢で描く
let openPartsForcedClosed = false;
const openPartWorkMatrix = new THREE.Matrix4();
const openPartWorkInverse = new THREE.Matrix4();
const openPartParentInverse = new THREE.Matrix4();

function openPartMeshBoneName(mesh, root) {
  for (let node = mesh; node && node !== root; node = node.parent) {
    const name = node.userData?.lo4fh6_original_rigid_bone_name;
    if (typeof name === 'string' && name) return name;
  }
  return '';
}

function openPartProgress(key) {
  if (openPartsForcedClosed) return 0;
  return openPartState.get(key)?.progress || 0;
}

// メッシュの形に、動く骨の番号の頂点の属性を付ける（無ければ 0 で作る）。同じ形を別の番号のメッシュと共有していたら、
// 形を写して分ける（車体の GLB は頂点を車の座標に焼き込んでいるので、ふつうは共有しない）。
function setOpenPartAttribute(mesh, slot) {
  let geometry = mesh.geometry;
  if (!geometry?.attributes?.position) return;
  const count = geometry.attributes.position.count;
  const current = geometry.userData.lo4OpenPartSlot;
  if (current !== undefined && current !== slot) {
    if (slot === 0) return;
    geometry = geometry.clone();
    mesh.geometry = geometry;
  }
  if (geometry.attributes.lo4OpenPart?.count === count && geometry.userData.lo4OpenPartSlot === slot) return;
  geometry.setAttribute('lo4OpenPart', new THREE.BufferAttribute(new Uint8Array(count).fill(slot), 1, false));
  geometry.userData.lo4OpenPartSlot = slot;
}

// 鏡写しの写し（記録の版 17）：元の骨 → [写しの骨]
function openPartMirrorSources() {
  const sources = new Map();
  for (const part of openParts.parts) {
    for (const copy of part.mirrorCopies || []) {
      if (!sources.has(copy.source)) sources.set(copy.source, []);
      sources.get(copy.source).push(copy.bone);
    }
  }
  return sources;
}

// 元のメッシュを組の根の座標で X の鏡に写した写しを作り、同じ親の下に置く（閉じている間は隠す）
const openPartMirrorScale = new THREE.Matrix4().makeScale(-1, 1, 1);
function makeOpenPartMirrorCopy(mesh, root, bone) {
  const copy = mesh.clone();
  copy.userData = {...mesh.userData, lo4MirrorCopy: true, lo4fh6_original_rigid_bone_name: bone};
  const parent = mesh.parent;
  parent.updateWorldMatrix(true, false);
  const matrix = mesh.matrix.clone().premultiply(parent.matrixWorld)
    .premultiply(new THREE.Matrix4().copy(root.matrixWorld).invert())
    .premultiply(openPartMirrorScale).premultiply(root.matrixWorld)
    .premultiply(new THREE.Matrix4().copy(parent.matrixWorld).invert());
  copy.matrixAutoUpdate = false;
  copy.matrix.copy(matrix);
  copy.matrixWorldNeedsUpdate = true;
  copy.visible = false;
  parent.add(copy);
  return copy;
}

// メッシュ 1 つを、骨の名前で部品の骨の値に結ぶ
function bindOpenPartMesh(mesh, root) {
  // 模様の層（liveryOverlayMaterial の子のメッシュ）は親のメッシュの子なので、親と一緒に動く。別に結ぶと二重に動く
  // （2026-12-08。確かめの口の「戻す差」が 3311・4264 のボンネット・427 の屋根で 3.6〜19 m を見つけた）
  if (mesh.userData?.lo4fh6_livery_overlay === true) return;
  const binding = openPartBinding(openParts, openPartMeshBoneName(mesh, root));
  if (!binding) {
    setOpenPartAttribute(mesh, 0);
    return;
  }
  let slot = 0;
  // 動く層（確かめた骨の層）。番号は動く層の組ごと（同じ組のメッシュは同じ「開いた → 閉じた」の行列）
  const moving = binding.layers.filter(layer => !layer.hiddenWhenOpen);
  if (moving.length) {
    const slotKey = moving.map(layer => `${layer.part.key}\u0000${layer.bone.name}`).join('\u0001');
    if (!openPartSlots.has(slotKey)) {
      const next = OPEN_PART_FIRST_SLOT + openPartSlots.size;
      openPartSlots.set(slotKey, next < OPEN_PART_SLOT_COUNT ? next : 0);
      if (next >= OPEN_PART_SLOT_COUNT) viewerEvent('open-parts-slot-full', slotKey, {limit: OPEN_PART_SLOT_COUNT});
    }
    slot = openPartSlots.get(slotKey);
  }
  setOpenPartAttribute(mesh, slot);
  const mirrorCopy = mesh.userData?.lo4MirrorCopy === true;
  openPartMeshes.push({root, mesh, part: binding.part, bone: binding.bone, layers: binding.layers,
    hiddenWhenOpen: !moving.length, hiddenWhenFullyOpen: binding.hiddenWhenFullyOpen, slot, closedMatrix: mesh.matrix.clone(), autoUpdate: mesh.matrixAutoUpdate,
    prevVisible: mirrorCopy ? true : null, moved: false, mirrorCopy});
}

function bindOpenPartRoot(root) {
  openPartBoundRoots.add(root);
  root.updateMatrixWorld(true);
  // 前に作った鏡写しの写しは外して作り直す（記録の版 17）
  const oldCopies = [];
  root.traverse(node => { if (node.userData?.lo4MirrorCopy === true) oldCopies.push(node); });
  for (const node of oldCopies) node.parent?.remove(node);
  const mirrorSources = openPartMirrorSources();
  const mirrorPending = [];
  root.traverse(mesh => {
    if (!mesh.isMesh) return;
    if (mirrorSources.size && mesh.userData?.lo4fh6_livery_overlay !== true) {
      for (const bone of mirrorSources.get(openPartMeshBoneName(mesh, root)) || []) mirrorPending.push({mesh, bone});
    }
    bindOpenPartMesh(mesh, root);
  });
  // 鏡写しの写しを作って結ぶ（写しの骨の値で動く。閉じている間は隠す）
  for (const {mesh, bone} of mirrorPending) {
    const copy = makeOpenPartMirrorCopy(mesh, root, bone);
    copy.userData.lo4OpenHidden = true;
    bindOpenPartMesh(copy, root);
  }
  openPartsPoseDirty = true;
}

// 契約が替わったら記録を読み直す。同じ車（記録の車と動きの記録の名前が同じ）なら開け閉めを保つ。
function syncOpenPartsContract() {
  const data = renderContract?.open_parts ?? null;
  if (data === openPartsContract) return;
  openPartsContract = data;
  openParts = normalizeOpenParts(data);
  if (openParts.status === 'pending') receiveDeferredOpenParts(data);
  const carKey = openParts.status === 'ready' ? `${data.car || ''}|${data.source?.clip || ''}` : '';
  if (carKey !== openPartsCarKey || vehicleFlipped) openPartState.clear();
  openPartsCarKey = carKey;
  for (const key of [...openPartState.keys()]) {
    if (!openParts.parts.some(part => part.key === key)) openPartState.delete(key);
  }
  openPartMeshes = [];
  openPartBoundRoots.clear();
  openPartSlots.clear();
  for (const matrix of OPEN_PART_CLOSED_UNIFORM.value) matrix.identity();
  updateOpenPartsControls();
}

// 準備中の開く部品の記録を受け取る（api/open-parts?record=<名前>。2026-12-12）。初めて開く車では、受け口が記録を
// 全部そろった段の後に作る。届いた時に、待ち始めた印がまだ今の契約の物（renderContract.open_parts が同じ）かを見て、
// 車・ボディキット・ペイントの切り替えや段の作り直しで契約が替わっていれば使わない（古い記録を混ぜない）。
let openPartsDeferredWaiting = null;
async function receiveDeferredOpenParts(data) {
  if (openPartsDeferredWaiting === data) return;
  openPartsDeferredWaiting = data;
  const record = String(data.record || '');
  const current = () => !viewerDisposed && renderContract?.open_parts === data;
  const adopt = (value, event, detail) => {
    renderContract.open_parts = value;
    viewerEvent(event, '', detail);
    syncOpenPartsContract();
    requestRender();
  };
  let failures = 0;
  try {
    while (current()) {
      let body = null;
      try {
        const response = await fetch(`./api/open-parts?record=${encodeURIComponent(record)}`,
          {cache: 'no-store', signal: loadAbort.signal});
        if (!response.ok) throw new Error('open-parts-http-' + response.status);
        body = await response.json();
        failures = 0;
      } catch (error) {
        if (loadAbort.signal.aborted || !current()) return;
        failures += 1;
        if (failures >= 5) {
          adopt({format: data.format, revision: data.revision, available: false,
            reason: String(error?.message || error)}, 'open-parts-deferred-failed', {record});
          return;
        }
        await new Promise(resolve => setTimeout(resolve, 1000));
        continue;
      }
      if (!current() || body?.record !== record) return;
      if (body.ready === true && body.open_parts && typeof body.open_parts === 'object') {
        adopt(body.open_parts, 'open-parts-deferred-ready', {record, seconds: body.seconds ?? null});
        return;
      }
      if (body.unknown === true) {
        adopt({format: data.format, revision: data.revision, available: false, reason: 'deferred-record-unknown'},
          'open-parts-deferred-failed', {record});
        return;
      }
    }
  } finally {
    if (openPartsDeferredWaiting === data) openPartsDeferredWaiting = null;
  }
}

// 今の組（variantRoots）に結ぶ。新しい組は結び、外れた組の記録は捨てる。
function syncOpenPartRoots() {
  const roots = new Set(variantRoots.values());
  let changed = false;
  if ([...openPartBoundRoots].some(root => !roots.has(root))) {
    openPartMeshes = openPartMeshes.filter(item => roots.has(item.root));
    for (const root of [...openPartBoundRoots]) if (!roots.has(root)) openPartBoundRoots.delete(root);
    changed = true;
  }
  for (const root of roots) {
    if (!openPartBoundRoots.has(root)) {
      bindOpenPartRoot(root);
      changed = true;
    }
  }
  if (changed) updateOpenPartsControls();
}

// 今の進みで、メッシュの行列・隠す物・シェーダーの行列を合わせる。
function applyOpenPartPoses() {
  openPartsPoseDirty = false;
  const slotDone = new Set();
  for (const item of openPartMeshes) {
    const {mesh, root, layers} = item;
    // 隠す：確かめていない骨の層の部品が開いている間と、開ききったら隠す部品（hidden_when_open）が開ききった後
    // 鏡写しの写し（記録の版 17）は、閉じている間は隠す（閉じた姿は main と同じに保つ）
    const hide = (item.mirrorCopy && layers.every(layer => openPartProgress(layer.part.key) <= 0)) || layers.some(layer => {
      const layerProgress = openPartProgress(layer.part.key);
      return (layer.hiddenWhenOpen && layerProgress > 0) || (layer.hiddenWhenFullyOpen && layerProgress >= 1);
    });
    if (hide && mesh.userData.lo4OpenHidden !== true) {
      item.prevVisible = mesh.visible;
      mesh.userData.lo4OpenHidden = true;
      mesh.visible = false;
    } else if (!hide && mesh.userData.lo4OpenHidden === true) {
      delete mesh.userData.lo4OpenHidden;
      mesh.visible = item.prevVisible !== false && meshPartVisible(mesh);
      item.prevVisible = null;
    }
    if (item.hiddenWhenOpen) continue;
    // 層の動きを重ねた行列（車の座標。内側の部品の動きから掛ける）。どの層も動いていなければ閉じた姿勢
    const layered = openPartLayersMatrix(layers, openPartProgress);
    if (!layered) {
      // 閉じた姿勢：一度も動かしていないメッシュには触れない（既定の見た目を main と同じに保つ）
      if (!item.moved) continue;
      item.moved = false;
      mesh.matrix.copy(item.closedMatrix);
      mesh.matrixAutoUpdate = item.autoUpdate;
      if (mesh.matrixAutoUpdate) mesh.matrix.decompose(mesh.position, mesh.quaternion, mesh.scale);
      if (item.slot && !slotDone.has(item.slot)) {
        slotDone.add(item.slot);
        OPEN_PART_CLOSED_UNIFORM.value[item.slot].identity();
      }
      continue;
    }
    // 車の座標（組の根の座標）での動き D を、世界の動き Dw ＝ 根 · D · 根⁻¹ にする
    root.updateWorldMatrix(true, false);
    openPartWorkMatrix.fromArray(layered);
    openPartWorkMatrix.premultiply(root.matrixWorld)
      .multiply(openPartWorkInverse.copy(root.matrixWorld).invert());
    if (item.slot && !slotDone.has(item.slot)) {
      slotDone.add(item.slot);
      OPEN_PART_CLOSED_UNIFORM.value[item.slot].copy(openPartWorkMatrix).invert();
    }
    // メッシュの行列 ＝ 親⁻¹ · Dw · 親 · 閉じた行列
    const parent = mesh.parent;
    if (parent) parent.updateWorldMatrix(true, false);
    item.moved = true;
    mesh.matrixAutoUpdate = false;
    mesh.matrix.copy(item.closedMatrix);
    if (parent) {
      mesh.matrix.premultiply(parent.matrixWorld).premultiply(openPartWorkMatrix)
        .premultiply(openPartParentInverse.copy(parent.matrixWorld).invert());
    } else {
      mesh.matrix.premultiply(openPartWorkMatrix);
    }
    mesh.matrixWorldNeedsUpdate = true;
  }
}

// 描くたびに呼ぶ（renderFrame）。動いている部品があれば true（続けて描く）。
function updateOpenParts(timestamp) {
  if (!modelReady) return false;
  syncOpenPartsContract();
  if (openParts.status !== 'ready') return false;
  syncOpenPartRoots();
  const dt = openPartsLastTimestamp === null ? 0 : Math.min(0.1, Math.max(0, (timestamp - openPartsLastTimestamp) / 1000));
  let moving = false;
  let black = 0;
  // 閉じきった部品がある（排他で押せなくしたボタンを見直す。2026-12-09）
  let closedNow = false;
  for (const part of openParts.parts) {
    const state = openPartState.get(part.key);
    if (!state) continue;
    // 暗転して切り替える部品：記録の fade_timing の黒の濃さで描画面を黒くし、jump_seconds の時に一気に姿勢を置き換える
    if (state.fade) {
      if (state.fade.start === null) state.fade.start = timestamp;
      const elapsed = (timestamp - state.fade.start) / 1000;
      if (!state.fade.swapped && elapsed >= part.fadeTiming.jumpSeconds) {
        state.progress = state.target;
        state.fade.swapped = true;
        openPartsPoseDirty = true;
        if (state.progress === 0) closedNow = true;
      }
      if (elapsed >= fadeDuration(part.fadeTiming)) {
        state.fade = null;
      } else {
        black = Math.max(black, fadeBlackAt(part.fadeTiming, elapsed));
        moving = true;
      }
      continue;
    }
    if (state.progress === state.target) continue;
    state.progress = stepOpenProgress(state.progress, state.target, dt, part.duration);
    openPartsPoseDirty = true;
    if (state.progress !== state.target) moving = true;
    else if (state.progress === 0) closedNow = true;
  }
  if (closedNow) updateOpenPartButtons();
  openPartsLastTimestamp = moving ? timestamp : null;
  if (openPartsFadeLayer) openPartsFadeLayer.style.opacity = black > 0 ? String(black) : '';
  if (openPartsPoseDirty) applyOpenPartPoses();
  return moving;
}

// 結んだメッシュがある部品（ボタンを出す部品）
function openPartsWithMeshes() {
  // 重ねる動きの層の部品も入れる（3616 のウイングのメッシュは、bone_part ではトランクの部品。2026-12-09）
  const keys = new Set(openPartMeshes.flatMap(item => item.layers.map(layer => layer.part.key)));
  return openParts.parts.filter(part => keys.has(part.key));
}

// 部品のボタンを出す部品（ゲームのガレージに、その部品だけを開ける点がある物。use が false の部品は出さず、動かさない）
function openPartsWithButtons() {
  return openPartsWithMeshes().filter(openPartHasButton);
}

// mode：'button'（部品のボタン。ゲームの点の開け方：fade の部品は暗転して切り替える）・'all'（全部開ける・全部閉める。
// 全部開けるはゲームと同じく曲線どおりに開ける。閉めるときは開けたときと同じ形で閉める）
// 部品が開いている（開けている途中を含む）か
function openPartIsOpen(key) {
  const state = openPartState.get(key);
  return Boolean(state && (state.target === 1 || state.progress > 0));
}

// 部品の排他（記録の版 10。ゲームの操作の点の前の条件）：閉じている必要がある部品が開いている間は開けられない
function openPartBlockedNow(part) {
  return openPartBlockers(part, openParts.parts, openPartIsOpen);
}

// 両方向の排他（記録の版 17）：動く範囲が重なる部品が開いている間は、この部品を閉めることもできない
function openPartCloseBlockedNow(part) {
  return openPartCloseBlockers(part, openParts.parts, openPartIsOpen);
}

function setOpenPartTargets(keys, open, mode = 'button') {
  if (vehicleFlipped) return;
  const opened = [];
  for (const key of keys) {
    const part = openParts.parts.find(item => item.key === key);
    if (!part || part.use !== true) continue;
    // ゲームでは、閉じている必要がある部品が開いている間は開けられない（全部開けるの部品は openPartsForOpenAll で選んである）
    if (open && mode === 'button' && openPartBlockedNow(part).length) continue;
    if (!open && mode === 'button' && openPartCloseBlockedNow(part).length) continue;
    if (open) opened.push(part);
    const state = openPartState.get(key) || {progress: 0, target: 0, fade: null, viaFade: false};
    const target = open ? 1 : 0;
    if (state.target === target && !state.fade) continue;
    const fade = mode === 'button' ? part.openAction === 'fade' : (!open && state.viaFade === true);
    state.target = target;
    state.fade = fade ? {start: null, swapped: false} : null;
    if (open) state.viaFade = fade;
    openPartState.set(key, state);
  }
  // 開けた部品が閉じている必要のある部品は閉じる（ゲームではトランクを開けると RC F の可動の空力部品が閉じる）。
  // 開けたときと同じ形（暗転で開けた物は暗転）で閉じる
  for (const part of opened) {
    for (const other of openPartsClosedBy(part, openParts.parts)) {
      const state = openPartState.get(other.key);
      if (!state || state.target !== 1) continue;
      state.target = 0;
      state.fade = state.viaFade ? {start: null, swapped: false} : null;
    }
  }
  openPartsLastTimestamp = null;
  updateOpenPartButtons();
  viewerEvent('open-parts', open ? 'open' : 'close', {keys: [...keys]});
  requestRender();
}

// 全部をすぐ閉じる（ひっくり返すとき）
function closeOpenPartsNow() {
  for (const state of openPartState.values()) { state.progress = 0; state.target = 0; state.fade = null; state.viaFade = false; }
  if (openPartsFadeLayer) openPartsFadeLayer.style.opacity = '';
  openPartsPoseDirty = true;
  if (openParts.status === 'ready') applyOpenPartPoses();
  updateOpenPartButtons();
}

// 6 方向の保存の間だけ閉じた姿勢で描く（fn の後に今の開け閉めへ戻す）
function withOpenPartsClosed(fn) {
  if (openParts.status !== 'ready' || ![...openPartState.values()].some(state => state.progress > 0)) return fn();
  openPartsForcedClosed = true;
  applyOpenPartPoses();
  try {
    return fn();
  } finally {
    openPartsForcedClosed = false;
    applyOpenPartPoses();
  }
}

function openPartButtonLabel(part, parts) {
  const {key, params} = openPartLabel(part, parts);
  const name = t(key, params);
  return part.doorStyle && part.doorStyle !== 'conventional'
    ? t('open_parts.with_style', {name, style: t(`open_parts.style.${part.doorStyle}`)}) : name;
}

function updateOpenPartButtons() {
  if (!openPartsList) return;
  for (const button of openPartsList.querySelectorAll('button[data-open-part]')) {
    const state = openPartState.get(button.dataset.openPart);
    button.setAttribute('aria-pressed', state?.target === 1 ? 'true' : 'false');
    // 閉じている部品で、閉じている必要がある部品が開いていれば押せなくして理由を出す（開いている部品は閉められる）
    const part = openParts.parts.find(item => item.key === button.dataset.openPart);
    // 開いている部品も、動く範囲が重なる部品が開いていれば閉められない（記録の版 17。MX-5 RF の屋根とトランク）
    const blockers = !part ? [] : state?.target !== 1 ? openPartBlockedNow(part) : openPartCloseBlockedNow(part);
    button.disabled = vehicleFlipped || blockers.length > 0;
    if (blockers.length) {
      button.dataset.blockedBy = blockers.map(other => other.key).join(' ');
      button.title = t(state?.target === 1 ? 'open_parts.close_blocked_title' : 'open_parts.blocked_title',
        {name: blockers.map(other => openPartButtonLabel(other, openParts.parts))
        .join('・')});
    } else if (button.dataset.blockedBy !== undefined) {
      delete button.dataset.blockedBy;
      button.title = button.dataset.baseTitle || '';
    }
  }
  // 記録の準備中（後から届く。2026-12-12）は押せない
  const pending = openParts.status === 'pending';
  if (openPartsOpenAllButton) openPartsOpenAllButton.disabled = vehicleFlipped || pending;
  if (openPartsCloseAllButton) openPartsCloseAllButton.disabled = vehicleFlipped || pending;
}

// 「車体・部品」の開け閉めの欄。開く部品が無い・記録が無い車では、欄を出さずに理由を出す。
function updateOpenPartsControls() {
  if (!openPartsControls || !openPartsList || !openPartsNote) return;
  const parts = openParts.status === 'ready' && openPartBoundRoots.size ? openPartsWithButtons() : [];
  const openAllParts = openParts.status === 'ready' && openPartBoundRoots.size
    ? openPartsForOpenAll(openPartsWithMeshes()) : [];
  let noteKey = '';
  // 記録の準備中は、欄と「全部開ける」「全部閉める」を出して押せなくし、準備中と書く（届いたら作り直す）
  const pending = openParts.status === 'pending';
  if (pending) noteKey = 'open_parts.pending';
  else if (openParts.status === 'unavailable') noteKey = 'open_parts.unavailable';
  else if (openParts.status === 'none') noteKey = 'open_parts.none';
  else if (openParts.status === 'ready' && openPartBoundRoots.size && !parts.length) noteKey = 'open_parts.no_meshes';
  else if (parts.length && vehicleFlipped) noteKey = 'open_parts.flipped';
  openPartsList.replaceChildren();
  for (const part of parts) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.openPart = part.key;
    button.textContent = openPartButtonLabel(part, parts);
    button.dataset.openAction = part.openAction;
    if (part.openAction === 'fade') {
      button.title = t(part.hiddenWhenOpen ? 'open_parts.fade_hide_title' : 'open_parts.fade_title');
    } else if (part.hiddenWhenOpen) {
      button.title = t('open_parts.hidden_when_open_title');
    }
    button.dataset.baseTitle = button.title;
    button.addEventListener('click', () => {
      const state = openPartState.get(part.key);
      setOpenPartTargets([part.key], state?.target !== 1);
    });
    openPartsList.append(button);
  }
  openPartsControls.classList.toggle('hidden', !pending && !parts.length && !openAllParts.length);
  if (openPartsOpenAllButton) openPartsOpenAllButton.classList.toggle('hidden', !pending && !openAllParts.length);
  // 全部開けるで開く部品が無い車は、全部閉めるも出さない（ゲームでも 3604 Jimco #179 Hammerhead には「すべて開ける」
  // 「すべて閉める」が無い。利用者の確かめ。全部閉めるの範囲は全部開けると同じ。記録の版 14）
  if (openPartsCloseAllButton) openPartsCloseAllButton.classList.toggle('hidden', !pending && !openAllParts.length);
  openPartsNote.textContent = noteKey ? t(noteKey) : '';
  openPartsNote.dataset.i18n = noteKey;
  openPartsNote.title = noteKey === 'open_parts.unavailable' ? openParts.reason : '';
  openPartsNote.classList.toggle('hidden', !noteKey);
  updateOpenPartButtons();
  updateBodyPartsEmptyNotice();
}

if (openPartsOpenAllButton) {
  // 全部開ける：ゲームの全部開ける操作と同じく、explode の部品だけを曲線どおりに開ける（2616 ならドア・ボンネット・ウイング。
  // トランクは入らない）。1 つずつの点しか無い部品（1477 のトランク・2487 の屋根）は、部品のボタンで開ける
  openPartsOpenAllButton.addEventListener('click', () => setOpenPartTargets(
    openPartsForOpenAll(openPartsWithMeshes()).map(part => part.key), true, 'all'));
}
if (openPartsCloseAllButton) {
  // 全部閉める：ゲームの全部閉める（CarEvents:Implode）と同じ範囲だけ（記録の implode。2026-12-09）。暗転して外した屋根など
  // 範囲の外の部品は、その部品のボタンでだけ閉じる。ひっくり返す・入れ替え・6 方向の保存の内部の閉じ方（closeOpenPartsNow・
  // withOpenPartsClosed・別の車の読み直し）は、今までどおり全部を閉じる
  openPartsCloseAllButton.addEventListener('click', () => setOpenPartTargets(
    openPartsWithMeshes().filter(openPartInCloseAll).map(part => part.key), false, 'all'));
}

// ── 開く部品の模様の確かめ（2026-12-08。再発を防ぐための口。撮影の道具・試験が読む） ──
// 開けると模様が消える・滑る誤りを機械で見つける。描く物は変えない（調べる間だけ開いた姿勢にして、元に戻す）。
// (1) 部品ごとに「模様を描くメッシュ」（塗装・窓の材質で許可面がある、または模様の層を重ねた）の数を、閉じた姿勢と
//     開いた姿勢で数える。意図して隠すメッシュ（確かめていない支柱・外す部品）は別に数え、それ以外で減ったら lost。
// (2) 動くメッシュの頂点を、開いた姿勢の行列で動かし、シェーダーと同じ lo4OpenPartClosed[番号] で閉じた姿勢へ戻して、
//     閉じた姿勢の位置との差（m）の最大を出す（番号の割り当て・逆行列の誤りを見つける）。頂点の属性の番号も比べる。
// (3) 模様の UV（uv3）があり、塗る場所に結び付いた（結び付けの値が 0 でない）外装の部品なのに模様を描かないメッシュを
//     数える（開け閉めに依らない。2616 のカーボンのドアの面の形）。
function openPartMeshDrawsLivery(mesh, root) {
  if (!mesh?.isMesh) return false;
  // 描く組の根の visible は描く間だけ切り替わるので見ない（根の手前まで）
  for (let node = mesh; node && node !== root; node = node.parent) if (node.visible === false) return false;
  if (mesh.userData?.lo4fh6_livery_overlay_added === true) return true;
  const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  return materials.some(material => {
    const uniforms = material?.uniforms || material?.userData?.lo4Uniforms;
    const allowed = uniforms?.meshAllowedSlots?.value;
    return Boolean(uniforms?.paintMap) && Boolean(allowed) && Array.from(allowed).some(value => Number(value) > 0);
  });
}

// 部品の色の記録（原本の材質のシェーダーの種類・ステッカーを重ねる印）
function openPartTrimRecord(mesh) {
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || mesh?.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  const group = renderContract?.body_trim_colors?.groups?.[sha];
  return {sha: sha.slice(0, 12), shaderFamily: String(group?.shader_family || ''), maskedLivery: group?.masked_livery === true,
    userLivery: typeof group?.user_livery === 'boolean' ? group.user_livery : null, alphaMode: String(group?.alpha_mode || ''),
    explicitNonPaintName: isExplicitNonPaintMaterialName(mesh), nonPaintShader: isOriginalNonPaintShaderMaterial(mesh),
    declaredRole: String(mesh?.userData?.lo4_role || ''), guarded: String(mesh?.userData?.lo4fh6_source_nonpaint_trim_guarded || ''),
    accessory: String(mesh?.userData?.lo4fh6_source_accessory_compare || ''), carbonTrim: sourcePaintRoleCarbonTrim(mesh),
    explicitNonPaintIdentity: isExplicitNonPaintIdentity(meshOwnIdentity(mesh)),
    groupState: String(paintGroupRecordForMesh(mesh)?.state || ''),
    groupFinish: String(paintGroupRecordForMesh(mesh)?.finish?.finish_material_name || '')};
}

function openPartsLiveryAudit() {
  const result = {status: openParts.status, parts: [], maxClosedError: 0, attributeMismatches: 0,
    liverylessBodyMeshes: [], overlaidBodyMeshes: [], ownIdentityRecovered: [], checkedVertices: 0, hiddenDrawingMeshes: []};
  if (openParts.status !== 'ready' || !openPartMeshes.length) return result;
  const savedState = new Map([...openPartState].map(([key, state]) => [key, {...state}]));
  const count = () => {
    const rows = new Map();
    for (const item of openPartMeshes) {
      const row = rows.get(item.part.key) || {drawing: 0, intendedHidden: 0};
      if (openPartMeshDrawsLivery(item.mesh, item.root)) row.drawing += 1;
      else if (item.mesh.userData.lo4OpenHidden === true) row.intendedHidden += 1;
      rows.set(item.part.key, row);
    }
    return rows;
  };
  const setAll = progress => {
    for (const part of openParts.parts) openPartState.set(part.key, {progress, target: progress});
    applyOpenPartPoses();
    for (const root of openPartBoundRoots) root.updateMatrixWorld(true);
  };
  const closedWorld = new Map();
  const point = new THREE.Vector3();
  try {
    setAll(0);
    const closed = count();
    // 閉じた姿で模様を描くメッシュ（開けると隠れるかを下で見る。2026-12-09）
    const drawingClosed = new Set(openPartMeshes.filter(item => openPartMeshDrawsLivery(item.mesh, item.root)));
    // 閉じた姿勢の頂点（メッシュごとに最大 64 点）
    for (const item of openPartMeshes) {
      const position = item.mesh.geometry?.attributes?.position;
      if (!position || item.hiddenWhenOpen || !item.slot) continue;
      const step = Math.max(1, Math.floor(position.count / 64));
      const rows = [];
      for (let index = 0; index < position.count; index += step) {
        rows.push([index, point.fromBufferAttribute(position, index).applyMatrix4(item.mesh.matrixWorld).clone()]);
      }
      closedWorld.set(item, rows);
      const attribute = item.mesh.geometry.attributes.lo4OpenPart;
      if (!attribute || attribute.getX(0) !== item.slot) result.attributeMismatches += 1;
    }
    setAll(1);
    const open = count();
    // (4) 開けると主な面が消える物（2026-12-09。2290 918 Spyder のウイングの板）：閉じた姿で模様を描き、開いた姿で隠れるメッシュの
    // うち、開ききったら隠す部品（暗転して外す・遠くへ飛ぶ）でない物
    for (const item of drawingClosed) {
      if (item.mesh.userData.lo4OpenHidden !== true || item.layers.some(layer => layer.hiddenWhenFullyOpen)) continue;
      result.hiddenDrawingMeshes.push({part: item.part.key, bone: item.bone.name,
        name: String(item.mesh.name || '').slice(0, 80)});
    }
    for (const [item, rows] of closedWorld) {
      const back = OPEN_PART_CLOSED_UNIFORM.value[item.slot];
      const position = item.mesh.geometry.attributes.position;
      for (const [index, before] of rows) {
        const recovered = point.fromBufferAttribute(position, index).applyMatrix4(item.mesh.matrixWorld).applyMatrix4(back);
        result.maxClosedError = Math.max(result.maxClosedError, recovered.distanceTo(before));
        result.checkedVertices += 1;
      }
    }
    for (const part of openParts.parts) {
      const before = closed.get(part.key);
      if (!before) continue;
      const after = open.get(part.key) || {drawing: 0, intendedHidden: 0};
      result.parts.push({key: part.key, motion: part.motion, closedDrawing: before.drawing,
        openDrawing: after.drawing, intendedHidden: after.intendedHidden,
        lost: Math.max(0, before.drawing - after.drawing - after.intendedHidden)});
    }
  } finally {
    openPartState.clear();
    for (const [key, state] of savedState) openPartState.set(key, state);
    applyOpenPartPoses();
    requestRender();
  }
  // (3) 外装の部品で模様を描かないメッシュ（模様の UV と塗る場所の結び付けがある物）。あわせて、入れ物の ModelBin の名前でなく
  // メッシュ自身の名前で判定したことで塗装に上がったメッシュ（ownIdentityRecovered）を数える
  const physical = variantRoots.get('physical') || model;
  physical?.traverse(mesh => {
    if (mesh.isMesh && mesh.userData?.lo4_role_recovery === 'trim_uv3_body'
        && isExplicitNonPaintIdentity(meshIdentity(mesh))) {
      result.ownIdentityRecovered.push({name: String(mesh.name || '').slice(0, 80),
        material: meshMaterialNameLower(mesh).slice(0, 60), bone: openPartMeshBoneName(mesh, physical)});
    }
  });
  physical?.traverse(mesh => {
    if (!mesh.isMesh || !mesh.geometry?.getAttribute('uv3') || !hasPaintGroupBinding(mesh)) return;
    if (meshCategory(mesh) === 'hidden') return;
    for (let node = mesh; node && node !== physical; node = node.parent) if (node.visible === false) return;
    const identity = meshIdentity(mesh);
    if (!exteriorLiveryIdentity(mesh)) return;
    if (openPartMeshDrawsLivery(mesh, physical)) {
      if (mesh.userData.lo4fh6_livery_overlay_added === true) {
        result.overlaidBodyMeshes.push({name: String(mesh.name || '').slice(0, 80),
          material: meshMaterialNameLower(mesh).slice(0, 60), ...openPartTrimRecord(mesh),
          // 2026-12-08 の決まり（名前で役割の補完に入らなかった部品を、原本の材質の印で重ねる）で増えた物
          byShaderFlag: mesh.userData?.lo4fh6_role_recovery_blocked !== 'original-nonpaint-shader'});
      }
      return;
    }
    result.liverylessBodyMeshes.push({
      name: String(mesh.name || '').slice(0, 80), material: meshMaterialNameLower(mesh).slice(0, 60),
      bone: openPartMeshBoneName(mesh, physical), category: meshCategory(mesh),
      blocked: mesh.userData.lo4fh6_role_recovery_blocked || '', noLiveryCarbon: mesh.userData.lo4fh6_no_livery_carbon_trim === true,
      overlay: maskedLiveryOverlayMesh(mesh), ...openPartTrimRecord(mesh)});
  });
  return result;
}
window.__lo4fh6OpenPartsLiveryAudit = openPartsLiveryAudit;

// 撮影の道具・試験が読む値
window.__lo4fh6OpenPartsProbe = () => ({
  status: openParts.status,
  reason: openParts.reason,
  flipped: vehicleFlipped,
  slots: openPartSlots.size,
  roots: openPartBoundRoots.size,
  parts: openParts.parts.map(part => ({
    key: part.key, event: part.event, motion: part.motion, doorStyle: part.doorStyle, use: part.use,
    openAction: part.openAction, explode: part.explode, hiddenWhenOpenRecord: part.hiddenWhenOpen,
    fading: Boolean(openPartState.get(part.key)?.fade), button: openPartHasButton(part),
    progress: openPartState.get(part.key)?.progress || 0, target: openPartState.get(part.key)?.target || 0,
    // メッシュの数は、重ねる動きの層にこの部品がある物も数える（2026-12-09）
    meshes: openPartMeshes.filter(item => item.layers.some(layer => layer.part === part)).length,
    hiddenWhenOpen: openPartMeshes.filter(item => item.layers.some(layer => layer.part === part
      && layer.hiddenWhenOpen)).length,
    hiddenWhenFullyOpen: openPartMeshes.filter(item => item.part === part && item.hiddenWhenFullyOpen).length,
    hiddenNow: openPartMeshes.filter(item => item.layers.some(layer => layer.part === part)
      && item.mesh.userData.lo4OpenHidden === true).length,
    // 2 つ以上の部品の動きを重ねるメッシュ
    stacked: openPartMeshes.filter(item => item.layers.length > 1 && item.layers.some(layer => layer.part === part)).length,
    // 支柱の確かめ（記録の版 8）で動かす骨に載るメッシュ
    aimMeshes: openPartMeshes.filter(item => item.layers.some(layer => layer.part === part
      && layer.bone.confirmedBy === 'aim')).length,
    // 両端の付け先から解いた骨（記録の版 13）で動かす骨に載るメッシュ
    linkageMeshes: openPartMeshes.filter(item => item.layers.some(layer => layer.part === part
      && layer.bone.confirmedBy === 'linkage')).length,
    label: openPartButtonLabel(part, openParts.parts),
  })),
});

// 撮影の道具・試験が、部品を途中の進みで止めて撮るための口（2026-12-09。開け途中の支柱・陰を確かめる）。
// progressByKey：{部品の key: 0〜1}。描く物の作りは変えず、ボタンと同じ進みの値だけを置く（動かさずにその姿勢で止める）
window.__lo4fh6OpenPartsPose = progressByKey => {
  if (openParts.status !== 'ready' || vehicleFlipped || !progressByKey || typeof progressByKey !== 'object') {
    return window.__lo4fh6OpenPartsProbe();
  }
  for (const [key, value] of Object.entries(progressByKey)) {
    const part = openParts.parts.find(item => item.key === key);
    const progress = Math.min(1, Math.max(0, Number(value) || 0));
    if (!part) continue;
    openPartState.set(key, {progress, target: progress, fade: null, viaFade: false});
  }
  openPartsPoseDirty = true;
  applyOpenPartPoses();
  updateOpenPartButtons();
  requestRender();
  return window.__lo4fh6OpenPartsProbe();
};

// 4 輪の中心の真ん中（x, z）。無ければ車の箱の真ん中。
function carGroundCenter(bounds) {
  const centers = activeVehicleAssembly()?.wheel_centers || {};
  const rows = ['front_left', 'front_right', 'rear_left', 'rear_right'].map(name => centers[name])
    .filter(center => Array.isArray(center) && center.length === 3 && center.every(v => Number.isFinite(Number(v))));
  if (rows.length === 4) {
    return new THREE.Vector2(rows.reduce((s, c) => s + Number(c[0]), 0) / 4, rows.reduce((s, c) => s + Number(c[2]), 0) / 4);
  }
  const center = bounds && !bounds.isEmpty() ? bounds.getCenter(new THREE.Vector3()) : new THREE.Vector3();
  return new THREE.Vector2(center.x, center.z);
}

// 床の高さ・車が決まったとき（configureGroundShadow）に、接地の陰と灯火の光を今の車に合わせる。
function updateCarGroundExtras(bounds) {
  const data = renderContract?.car_lights;
  const valid = data?.schema === 'lo4fh6.car-lights.v1';
  const center = carGroundCenter(bounds);
  // 接地の陰
  const ground = valid ? data.ground_ao : null;
  const size = Number(ground?.size_m);
  carGroundAoMaterial.uniforms.lo4AoCenter.value.copy(center);
  carGroundAoMaterial.uniforms.lo4AoSize.value = Number.isFinite(size) && size > 0 ? size : 10.0;
  carGroundAo.scale.setScalar(carGroundAoMaterial.uniforms.lo4AoSize.value / 10.0);
  carGroundAo.position.set(center.x, floor.position.y + 0.0015, center.y);
  const file = String(ground?.file || '');
  if (file !== carGroundAoFile) {
    carGroundAoFile = file;
    carGroundAoTexture = null;
    carGroundAoMaterial.uniforms.lo4AoMap.value = null;
    carGroundAo.visible = false;
    if (file && ground.swatch) {
      loadBodyTrimSwatchTexture(ground.swatch, false).then(texture => {
        if (viewerDisposed || carGroundAoFile !== file) return;
        carGroundAoTexture = trackTexture(texture);
        carGroundAoMaterial.uniforms.lo4AoMap.value = texture;
        carGroundAo.visible = true;
        viewerEvent('car-ground-ao', file, {size: carGroundAoMaterial.uniforms.lo4AoSize.value});
        requestRender();
      }).catch(() => {
        if (!viewerDisposed) viewerEvent('car-ground-ao-failed', file, {});
      });
    }
  } else if (carGroundAoTexture) {
    carGroundAo.visible = true;
  }
  // 灯火の光
  const lights = valid && Array.isArray(data.lights) ? data.lights : [];
  carLightPoolSources = lights.filter(row => [row?.position, row?.direction, row?.color].every(
    v => Array.isArray(v) && v.length === 3 && v.every(n => Number.isFinite(Number(n))))
    && Number(row.intensity) > 0 && Number(row.range) > 0 && Number(row.cone_deg) > 0).slice(0, CAR_LIGHT_POOL_MAX);
  const uniforms = carLightPoolMaterial.uniforms;
  carLightPoolSources.forEach((row, index) => {
    const [px, py, pz] = row.position.map(Number);
    const [dx, dy, dz] = row.direction.map(Number);
    uniforms.lo4Pos.value[index].set(px * CAR_LIGHTS_SCENE_X, py, pz);
    uniforms.lo4Dir.value[index].set(dx * CAR_LIGHTS_SCENE_X, dy, dz).normalize();
    uniforms.lo4Color.value[index].set(...row.color.map(Number)).multiplyScalar(Number(row.intensity) * CAR_LIGHT_POOL_SCALE);
    row.lo4BaseColor = uniforms.lo4Color.value[index].clone();
    const half = THREE.MathUtils.degToRad(Math.min(Number(row.cone_deg), 178) / 2);
    uniforms.lo4Shape.value[index].set(Number(row.range), Math.cos(half), Math.cos(half * 0.55));
    uniforms.lo4Warm.value[index] = CAR_LIGHT_PROJECTION_WARM[String(row.projection || '')] ?? 1.0;
  });
  carLightPool.position.set(center.x, floor.position.y + 0.002, center.y);
  carLightPool.visible = carLightPoolSources.length > 0;
  {
    const box = displayedVehicleBounds(bounds);
    const length = box && !box.isEmpty() ? box.getSize(new THREE.Vector3()).z : 0;
    uniforms.lo4CarLength.value = length > 1 && length < 30 ? length : 4.0;
  }
  updateCarLampGlows(valid ? data.glows : []);
  viewerEvent('car-lights', String(carLightPoolSources.length), {
    floorY: floor.position.y, center: center.toArray(), lamps: carLampMeshCenters(),
    sources: carLightPoolSources.map((row, index) => uniforms.lo4Pos.value[index].toArray().map(v => Math.round(v * 1000) / 1000)),
  });
}

// 場面の灯の部品（前照灯・尾灯の左右）の箱の真ん中（診断の知らせ用。左右・前後の向きの確かめ）
function carLampMeshCenters() {
  const found = {};
  model?.traverse(child => {
    const name = String(child.name || '').toLowerCase();
    const key = ['headlightl', 'headlightr', 'taillightl', 'taillightr'].find(prefix => name.startsWith(prefix));
    if (!key || found[key] || !child.isMesh) return;
    const box = new THREE.Box3().setFromObject(child);
    if (!box.isEmpty()) found[key] = box.getCenter(new THREE.Vector3()).toArray().map(v => Math.round(v * 1000) / 1000);
  });
  return found;
}

function applyEnvironmentPresentation() {
  const homeSoft = environmentMode === 'home_soft';
  const look = sceneLightingLook();
  renderer.toneMappingExposure = lo4ToneMappingExposureFor(homeSoft ? look.exposure : 1.12);
  scene.background.setHex(homeSoft ? look.background : 0x090b0e);
  // 照明の色（2026-12-09）。背景は壁と同じ色を掛ける。標準では何もしない
  const tint = lightColorLook();
  if (tint) scene.background.multiply(lightColorTint(tint.envSide, tint));
  floorBaseMaterial.color.setHex(homeSoft ? look.floor.color : 0x11161a);
  floorBaseMaterial.roughness = homeSoft ? look.floor.roughness : 0.86;
  floorBaseMaterial.metalness = homeSoft ? look.floor.metalness : 0.05;
  floorBaseMaterial.envMapIntensity = homeSoft ? look.floor.envMapIntensity : 1.0;
  floorBaseMaterial.needsUpdate = true;
  if (wheelTireInspectionScope) {
    floor.visible = false;
    contactShadowCatcher.visible = false;
  }
  if (presentationCompositeMaterial) {
    presentationCompositeMaterial.uniforms.lo4Exposure.value = renderer.toneMappingExposure;
  }
  applyLiveryColorGrade();
  applyGlassOpacityProfile();
  applyGarageWalls();
  applyStudioBackdrop();
}

let model = null;
let homeCamera = camera.position.clone();
let homeTarget = controls.target.clone();
// 運転席からの視点（2026-12-07。関数は resetView の後）
const driverViewButtons = [...document.querySelectorAll('[data-driver-view]')];
const driverZoomButton = document.querySelector('#driver-view-zoom');
const EXTERIOR_CAMERA_FOV = camera.fov;
// 回転の中心を目の少し先に置く距離（メートル）。0 にはできない（OrbitControls が向きを決められない）
const DRIVER_VIEW_TARGET_DISTANCE = 0.05;
// 入っている間だけの状態：{direction, zoomed, eyes}。外の視点のときは null
let driverViewState = null;
// 今の車で求めた目の位置（driverEyePosition の結果）。車・部品が替わったら作り直す
let driverViewEstimate = null;
let driverViewEstimateModel = null;
let driverViewEstimateVersion = -1;
let paintMaterials = [];
let glassMaterials = [];
let renderContract = null;
let currentManifest = null;
let baseDetailNormalTexture = null;
// 細かい凹凸の無いペイントの材質に渡す、平らな凹凸のテクスチャ（1×1。シェーダーは凹凸の塊を飛ばすので中身は使わない。
// 2026-11-20）。ページで 1 つを使い回し、差し替えでは捨てない（persistentPageResources）。
let flatDetailNormalTexture = null;
function flatDetailNormal() {
  if (!flatDetailNormalTexture) {
    flatDetailNormalTexture = new THREE.DataTexture(new Uint8Array([128, 128, 255, 255]), 1, 1, THREE.RGBAFormat);
    flatDetailNormalTexture.name = 'lo4fh6-flat-detail-normal';
    flatDetailNormalTexture.needsUpdate = true;
  }
  return flatDetailNormalTexture;
}
let baseDetailNormalProbeTextures = new Map();
let baseDetailMaskProbeTextures = new Map();
let carbonUvAttributeSummary = null;
let selectedPartOptions = new Map();
let selectablePartGroups = new Map();
let activeSectionFilter = 'all';
let variantRoots = new Map();
let variantPaintMaterials = new Map();
let variantGlassMaterials = new Map();
// r390：材質バリエーションが要求されるまで元シーンだけを保持する。
let variantCounts = new Map();
let variantSourceModel = null;
let variantSourceProjectionBounds = null;
let variantSourcePaintTexture = null;
let variantSourceMasks = null;
let viewerDisplayReportSaved = false;
let inspectionWheelGroups = new Map();
let stockWheelAssetInventories = new Map();
let compareRenderTargetA = null;
let compareRenderTargetB = null;
let compareCompositeScene = null;
let compareCompositeCamera = null;
let compareCompositeMaterial = null;
let presentationRenderTarget = null;
let presentationCompositeScene = null;
let presentationCompositeCamera = null;
let presentationCompositeMaterial = null;
let presentationAAEnabled = true;
let presentationAAFallbackReason = '';

applyEnvironmentPresentation();

function setStatus(message, error = false) {
  // 通常のエラー・ロード中などの通知は既存のまま維持。
  // 保存の結果だけ外側クリックで閉じられる状態にする。
  status.classList.remove('lo4fh6-save-notice');
  status.textContent = message;
  status.classList.toggle('hidden', !message);
  status.classList.toggle('error', error);
}

// 保存の知らせを出した時刻（performance.now()）。知らせを出したクリック自体では閉じないために使う
let saveNoticeShownAt = -Infinity;
function showImageSaveNotice(message, error = false) {
  setStatus(message, error);
  if (message) {
    status.classList.add('lo4fh6-save-notice');
    saveNoticeShownAt = performance.now();
  }
}

document.addEventListener('click', event => {
  if (!status.classList.contains('lo4fh6-save-notice')) return;
  if (status.contains(event.target)) return;
  // 知らせより前に始まったクリック（6 方向の保存で、保存の窓がすぐ失敗したときの同じクリック）では閉じない
  // （2026-11-30。以前は同じクリックが document まで伝わって、失敗の文がすぐ消えていた）
  if (event.timeStamp <= saveNoticeShownAt) return;
  setStatus('');
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && status.classList.contains('lo4fh6-save-notice')) setStatus('');
});

// GPU のペイントの札の最後の状態（言語を変えたときに同じ状態で書き直す。2026-11-29）
let gpuPaintStatusState = null;
function refreshGpuPaintStatus() {
  if (gpuPaintStatusState) setGpuPaintStatus(gpuPaintStatusState.usedGpu, gpuPaintStatusState.reason);
}

function setGpuPaintStatus(usedGpu, reason = '') {
  if (!gpuPaintInfo) return;
  gpuPaintStatusState = {usedGpu, reason};
  const active = Boolean(usedGpu);
  gpuPaintInfo.textContent = active ? t('status.gpu_paint_active')
    : (getLanguage() === 'ja' && !/[\u3040-\u30ff\u3400-\u9fff]/.test(String(reason || ''))
      ? t('status.gpu_paint_unavailable', {detail: String(reason || '')}) : String(reason || 'GPU-only paint unavailable'));
  gpuPaintInfo.classList.toggle('hidden', active);
  gpuPaintInfo.classList.toggle('warning', !active);
  gpuPaintInfo.title = active ? '' : gpuPaintInfo.textContent;
}

// ペイントのフォルダー・ZIP を窓へドラッグすると、この窓で開く（livery-drop.js。窓の API があるときだけ）
window.installLiveryDrop?.({report: setStatus, open: (name, files) => window.pywebview?.api?.drop_livery?.(name, files)});

function showRasterOmissionNotice(omissions, layerCount) {
  // 省いて表示したもの（ゲームに無いステッカー、GameDB が無いために画像を引けないゲームのロゴのステッカー）と、
  // GameDB が無いときの簡易の車輪を、画面の上の注意の帯に出す（黙って省かない）。
  const items = Array.isArray(omissions) ? omissions : [];
  const noGamedb = items.filter(item => item?.reason === 'gamedb-unavailable');
  const others = items.filter(item => item?.reason !== 'gamedb-unavailable');
  const layers = Number(layerCount) || 0;
  const messages = [];
  if (gamedbMissing) messages.push(t(gamedbEstimated ? 'warning.estimated_wheels' : gamedbCarMissing ? 'warning.no_gamedb_car' : 'warning.no_gamedb_wheels'));
  if (noGamedb.length) {
    messages.push(t('warning.raster_decals_no_gamedb', {
      count: noGamedb.length, layers: (others.length ? 0 : layers) || noGamedb.length,
    }));
  }
  const ids = others.map(item => Number(item?.raster_id)).filter(Number.isSafeInteger);
  if (ids.length) {
    messages.push(t('warning.raster_decals_omitted', {
      count: ids.length, ids: ids.join(', '), layers: (noGamedb.length ? 0 : layers) || ids.length,
    }));
  }
  if (!messages.length) return;
  const message = messages.join(' ');
  if (renderErrorWarning) {
    renderErrorWarning.textContent = message;
    renderErrorWarning.classList.remove('hidden');
  }
  const allIds = items.map(item => Number(item?.raster_id)).filter(Number.isSafeInteger);
  if (allIds.length) viewerEvent('raster-decals-omitted', message, {rasterIds: allIds, layerCount: layers});
  if (gamedbMissing) viewerEvent('gamedb-missing', message, {rasterIds: allIds, layerCount: layers});
}

function updateDemoTitle() {
  if (!currentManifest) return;
  const actual = currentManifest.livery?.title || t('status.loading_livery');
  title.textContent = maskedDemoText(actual, demoHideTitle.checked, t('demo.title_redacted'));
}
function changeDemoTextPrivacy() {
  updateDemoTitle();
  updateVehicleInfo();
  saveViewerDisplaySetting('demo_hide_title', demoHideTitle.checked);
  saveViewerDisplaySetting('demo_hide_source', demoHideSource.checked);
}
// 保存する画像（現在視点・6方向）の下の帯に書く、ペイントの情報（2026-11-21）。タイトルはペイントから読んだ物を先に使い、
// 作成者とアップロード日は Organizer から届いた物を使う。「タイトル・作成者を隠す」がオンのときは、どちらも伏せる。
// アップロード日は Organizer から DD/MM/YYYY で届く。今の言語の日付の形に書き直す（読めない形はそのまま。2026-12-09）。
function captureCaptionFields(capturedAt) {
  const organizer = currentManifest?.capture_caption || {};
  const titleText = String(currentManifest?.livery?.title || organizer.title || organizer.vehicle_name || '').trim();
  const creatorText = String(organizer.creator_name || '').trim();
  return {
    title: titleText ? maskedDemoText(titleText, demoHideTitle.checked, t('demo.title_redacted')) : '',
    creator: creatorText ? maskedDemoText(creatorText, demoHideTitle.checked, t('demo.creator_redacted')) : '',
    uploadDate: formatDisplayDateText(String(organizer.upload_date || '').trim(), getLanguage()),
    capturedAt: formatCaptureTime(capturedAt, getLanguage()),
  };
}
function withCaptureCaption(image, capturedAt) {
  return appendCaptureCaption({
    image,
    fields: captureCaptionFields(capturedAt),
    labels: {
      creator: t('capture.caption.creator'),
      uploaded: t('capture.caption.uploaded'),
      captured: t('capture.caption.captured'),
    },
    createCanvas: () => document.createElement('canvas'),
  });
}
function changeDemoMosaicPrivacy() {
  applyDemoMosaicPrivacy();
  saveViewerDisplaySetting('demo_mosaic', demoMosaicBody.checked);
}
function changeDemoMosaicStrength() {
  saveViewerDisplaySetting('demo_mosaic_strength', Number(demoMosaicStrength.value));
  requestRender();
}
function applyDemoMosaicPrivacy() {
  // Mask適用済みの1フレームが正常終了するまでは利用不可として扱う。
  viewport.classList.toggle('demo-vehicle-pending', demoMosaicBody.checked);
  viewport.classList.remove('demo-vehicle-failed');
  demoMosaicStrength.disabled = !demoMosaicBody.checked;
  if (!demoMosaicBody.checked) {
    demoVehicleMosaic?.dispose();
    demoVehicleMosaic = null;
  }
  requestRender();
}
function updateVehicleInfo() {
  if (!currentManifest) return;
  const modelCode = currentManifest.vehicle?.model_code || (getLanguage() === 'ja' ? '車両不明' : 'Unresolved car');
  const carId = currentManifest.livery?.target_car_id || '?';
  const placements = currentManifest.livery?.logical_placement_count || 0;
  const sourceFolderName = String(currentManifest.source?.source_folder_name || '').trim();
  const sourceSuffix = sourceFolderName ? ` · ${maskedDemoText(sourceFolderName, demoHideSource.checked, t('demo.source_redacted'))}` : '';
  vehicle.textContent = `${modelCode} · Car ID ${carId} · ${placements} ${getLanguage() === 'ja' ? '配置' : 'placements'}${sourceSuffix}`;
}

function gameDbTireSizeLabel(assembly, wheelName) {
  const dimensions = assembly?.wheel_dimensions?.[wheelName] || {};
  const widthMm = Math.round(Number(dimensions.tire_width) * 1000);
  const aspect = Math.round(Number(dimensions.tire_aspect));
  const diameter = Number(dimensions.wheel_diameter_in);
  if (!Number.isFinite(widthMm) || widthMm <= 0 || !Number.isFinite(aspect) || aspect <= 0 || !Number.isFinite(diameter) || diameter <= 0) return '';
  return `${widthMm}/${aspect} R${Number.isInteger(diameter) ? diameter : diameter.toFixed(1)}`;
}

function updateAssemblyInfo() {
  if (!assemblyInfo) return;
  const assembly = activeVehicleAssembly();
  if (assembly?.source !== 'local-fh6-gamedb') {
    assemblyInfo.textContent = '';
    assemblyInfo.classList.add('hidden');
    return;
  }
  const body = Number(assembly.car_body_id);
  const front = gameDbTireSizeLabel(assembly, 'front_left');
  const rear = gameDbTireSizeLabel(assembly, 'rear_left');
  const wheelbase = Number(assembly.wheelbase);
  const frontTrack = Number(assembly.front_track_outer);
  const rearTrack = Number(assembly.rear_track_outer);
  if (!Number.isInteger(body) || !front || !rear || ![wheelbase, frontTrack, rearTrack].every(Number.isFinite)) {
    assemblyInfo.textContent = '';
    assemblyInfo.classList.add('hidden');
    return;
  }
  assemblyInfo.textContent = t('info.assembly_gamedb', {
    body,
    front,
    rear,
    wheelbase: wheelbase.toFixed(3),
    frontTrack: frontTrack.toFixed(3),
    rearTrack: rearTrack.toFixed(3),
  });
  // 「ホイール」チェックは表示トグルであり原本車輪選択ではない。
  // 使用中の実描画入口を常に示し、代用輪を原本輪の成功と誤認させない。
  const wheelModeKey = {
    'proxy': 'info.wheel_mode_proxy',
    'stock': 'info.wheel_mode_stock',
    'game-fit': 'info.wheel_mode_game_fit',
    'source-verified': 'info.wheel_mode_source_verified',
  }[wheelSource];
  assemblyInfo.textContent += '\n' + t('info.wheel_rendering', {
    mode: wheelModeKey ? t(wheelModeKey) : wheelSource, source: wheelSource});
  assemblyInfo.textContent += '\n' + t(wheelSource !== 'source-verified'
    ? 'info.wheel_gpu_audit_inactive' : 'info.wheel_gpu_audit_pending');
  const morphTruth = renderContract?.assembly_truth || {};
  if (morphTruth.wheelstyle_morph_applied === true) {
    const morphBody = Number(morphTruth.wheelstyle_morph_car_body_id);
    const internal = String(morphTruth.wheelstyle_morph_source || '') === 'independent-local-modelbin';
    const key = internal
      ? (Number.isInteger(morphBody) && morphBody === body
        ? 'info.assembly_morph_internal_active'
        : 'info.assembly_morph_internal_other_body')
      : (Number.isInteger(morphBody) && morphBody === body
        ? 'info.assembly_morph_reference_active'
        : 'info.assembly_morph_reference_other_body');
    assemblyInfo.textContent += t(key, {body: Number.isInteger(morphBody) ? morphBody : '?'});
  }
  assemblyInfo.classList.remove('hidden');
}

// 同一3Dモデルを複数の描画モードへ展開するとき、ユーザー向け診断文だけを
// 重複表示しない。値が異なるモードの行は残し、GPUイベントや描画処理は変更しない。
function appendDistinctAssemblyDiagnosticLine(line) {
  if (!assemblyInfo || typeof line !== 'string' || !line) return false;
  if (assemblyInfo.textContent.split('\n').includes(line)) return false;
  assemblyInfo.textContent += '\n' + line;
  assemblyInfo.classList.remove('hidden');
  return true;
}

function rgbaHexToColorNumber(value, fallback = 0xc7cbd0) {
  const text = String(value || '').trim();
  const match = /^#?([0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?$/.exec(text);
  return match ? Number.parseInt(match[1], 16) : fallback;
}

function homeSoftBasePaintColor(colorNumber, basePaint = assetRoutingBasePaint()) {
  if (environmentMode !== 'home_soft') return colorNumber;
  const materialName = String(basePaint?.material_name || '').toLowerCase();
  // r104の濃いピンクの補正はAluminumPolishedのSakura Miko参照から得た。
  // すべての仕上げに適用するとAluminumBrushedの赤が不必要に暗くなるため、
  // 測定対象の材質に限定し、他の復号済み色は原本値を維持する。
  if (materialName !== 'aluminumpolished') return colorNumber;
  const color = new THREE.Color(colorNumber);
  const hsl = {};
  color.getHSL(hsl);
  color.setHSL(hsl.h, Math.min(1.0, hsl.s * 1.02), Math.max(0.0, Math.min(1.0, hsl.l * 0.82)));
  return color.getHex();
}

function assetRoutingBasePaint() {
  return renderContract?.base_paint_material || {};
}

// 部品の記録（sourceFinish）が、車体全体の塗装（base_paint_material）と別の仕上げ・色か。
// 記録が無い部品は全体の塗装のまま（false）。
function sourceFinishDiffersFromBasePaint(sourceFinish, basePaint = assetRoutingBasePaint()) {
  if (!sourceFinish) return false;
  const hex = value => String(value || '').toLowerCase();
  return Number(sourceFinish.finish_code_raw) !== Number(basePaint?.finish_id)
    || hex(sourceFinish.primary_color_rgba_hex) !== hex(basePaint?.primary_color_rgba_hex)
    || (sourceFinish.secondary_color_rgba_hex !== null
        && hex(sourceFinish.secondary_color_rgba_hex) !== hex(basePaint?.secondary_color_rgba_hex));
}

// メーカー指定色の部品の記録（仕上げの番号 0・工場出荷色）が、車体の地の塗装（メーカー指定色から決めた base_paint_material）と
// 同じ塗装か（2026-11-29）。地の塗装の記録は仕上げの番号（finish_id）を持たないので、sourceFinishDiffersFromBasePaint は
// 違うと判定する。角度の色（カメレオン塗装）とラメは、選択番号付きの記録で、色が地の塗装と同じときだけ地の塗装のものを使う
// （同じ塗装の記録なので、原本でも同じ材質・同じラメになる）。
function sourceFinishIsManufacturerBasePaint(sourceFinish, basePaint = assetRoutingBasePaint()) {
  if (!sourceFinish || !Number.isInteger(sourceFinish.manufacturer_selector_raw)) return false;
  if (!['manufacturer_selector', 'implicit_or_default'].includes(String(basePaint?.source_kind || ''))) return false;
  const hex = value => String(value || '').toLowerCase();
  return Number(sourceFinish.finish_code_raw) === 0 && hex(sourceFinish.primary_color_rgba_hex) !== ''
    && hex(sourceFinish.primary_color_rgba_hex) === hex(basePaint?.primary_color_rgba_hex);
}

// 仕上げの番号ごとの材質の表（Python の finish_materials。2026-11-29）の行。無ければ null。
function finishMaterialRow(code) {
  const table = renderContract?.finish_materials;
  if (table?.schema !== 'lo4fh6.finish-materials.v1' || !Number.isInteger(Number(code))) return null;
  const row = table.finishes?.[String(Number(code))];
  return row && !row.error && row.viewer_candidate ? row : null;
}

// メーカー指定色の塗装の部品の、項目の材質の行（2026-12-07。Python の仕上げの表の "maker:材質名" の行）。
// 項目の材質が車体の地の塗装と同じ（先頭の項目の Body・Hood 等で、色も同じ）なら null（地の塗装のまま描く）。
function manufacturerSlotMaterialRow(sourceFinish) {
  if (!sourceFinish || !Number.isInteger(sourceFinish.manufacturer_selector_raw)) return null;
  const key = String(sourceFinish.manufacturer_material_key || '');
  const row = key.startsWith('maker:') ? renderContract?.finish_materials?.finishes?.[key] : null;
  if (!row || row.error || !row.viewer_candidate) return null;
  const sameAsBase = sourceFinishIsManufacturerBasePaint(sourceFinish)
    && String(row.material_name || '').toLowerCase() === String(assetRoutingBasePaint()?.material_name || '').toLowerCase();
  return sameAsBase ? null : row;
}

// 部品の記録の仕上げの行：仕上げの番号の行、無ければメーカー指定色の項目の材質の行（2026-12-07）。
function sourceFinishMaterialRow(sourceFinish) {
  return sourceFinish ? (finishMaterialRow(sourceFinish.finish_code_raw) || manufacturerSlotMaterialRow(sourceFinish)) : null;
}

// 部品の記録の仕上げ（sourceFinish）を、車体の地の塗装（base_paint_material）と同じ形にする（2026-11-29）。
// ボンネット・ウイング・Body_Secondary 等の記録の仕上げが車体と違うとき、その仕上げ自体の光沢・金属度・上塗り・ラメ・
// 2 色で描く（ミラーの group.viewer_candidate と同じ決め方）。表に仕上げが無ければ null（今までどおり）。
// メーカー指定色の部品は、その塗る場所の項目の材質（カーボン・艶消し・工場出荷色等）で描く（2026-12-07）。
function sourceFinishPartPaint(sourceFinish) {
  const row = sourceFinishMaterialRow(sourceFinish);
  if (!row) return null;
  return {
    manufacturer_slot: !finishMaterialRow(sourceFinish.finish_code_raw),
    finish_id: Number(sourceFinish.finish_code_raw),
    material_name: row.material_name,
    shader_family: row.shader_family,
    game_material_parameters: row.game_material_parameters || {},
    viewer_candidate: row.viewer_candidate || {},
    primary_color_rgba_hex: sourceFinish.primary_color_rgba_hex ?? null,
    secondary_color_rgba_hex: sourceFinish.secondary_color_rgba_hex ?? null,
  };
}

// 車体の材質に貼る仕上げの画像（2026-11-29）。部品ごとの仕上げ（sourceBoundPaint・partPaint）はその仕上げ、
// それ以外は車体の地の塗装の仕上げ。凹凸（normal）は部品ごとの仕上げだけ（車体の地の塗装の凹凸は今までどおり
// base_paint_material.detail_normal）。画像が無い・読めなければ使わない（今までどおり単色）。
function finishLookForMaterial(profile, kind, sourceFinish, sourceBoundPaint, partPaint) {
  const look = {map: null, rmao: null, normal: null, normalScale: 1.0, roughnessShift: 0.0, selfColored: false,
    weave: null, weaveStrength: 0.0};
  if (profile !== 'asset_routing' || kind !== 'body') return look;
  const partFinish = Boolean(sourceBoundPaint || partPaint);
  const code = partFinish ? sourceFinish.finish_code_raw
    : (sourceFinishDiffersFromBasePaint(sourceFinish) ? null : assetRoutingBasePaint()?.finish_id);
  const row = partFinish ? sourceFinishMaterialRow(sourceFinish) : finishMaterialRow(code);
  if (!row) return look;
  const pattern = finishTextureView(row.pattern);
  const rmao = finishTextureView(row.rmao);
  look.map = pattern || (rmao ? finishTextureView(row.rmao, true) : null);
  look.rmao = rmao;
  look.selfColored = Boolean(pattern && row.pattern.self_colored === true);
  const shift = Number(row.game_material_parameters?.roughness_shift);
  look.roughnessShift = Number.isFinite(shift) ? shift : 0.0;
  if (partFinish) {
    // カーボンの糸の向きのマスク（法線と同じ UV・繰り返し。2026-12-07）
    look.weave = row.weave ? finishTextureView(row.weave) : null;
    look.weaveStrength = Number(row.weave?.anisotropy) || 0.0;
    look.normal = finishTextureView(row.normal);
    const intensity = Number(row.normal?.intensity);
    if (look.normal && Number.isFinite(intensity)) look.normalScale = Math.max(0.0, Math.min(4.0, intensity));
  }
  return look;
}

// ゆず肌（上塗りの細かい波。2026-11-29）：塗装の系統の仕上げの OrangePeelNormal_Texture を上塗りの法線
// （clearcoatNormalMap）に貼る。画像の凹凸はもともと弱く（法線の R・G は 125〜130）、材質の強さ
// OrangePeelStrength（どの塗装も 0.1）をそのまま掛けると見えないので、強さ × ORANGE_PEEL_SCALE_PER_STRENGTH を
// 法線の倍率にする（強さ 0.1 で倍率 1.5、傾き 約 ±2°。近くで映り込みが少し揺れる程度の控えめな近似で、ゲームの式そのものでは
// ない。倍率 3 では暗い所の映り込みの揺れが目立った）。
// 仕上げの決め方は finishLookForMaterial と同じ（部品ごとの仕上げはその仕上げ、ほかは車体の地の塗装）。
// 上塗りはステッカーの上にも掛かる（塗装の材質の ClearCoatOnLiveryBool はほぼすべて真）ので、ゆず肌も掛かる。
const ORANGE_PEEL_SCALE_PER_STRENGTH = 15.0;
function orangePeelLookForMaterial(profile, kind, sourceFinish, sourceBoundPaint, partPaint) {
  const look = {map: null, scale: 0.0};
  if (profile !== 'asset_routing' || kind !== 'body') return look;
  const partFinish = Boolean(sourceBoundPaint || partPaint);
  const code = partFinish ? sourceFinish.finish_code_raw
    : (sourceFinishDiffersFromBasePaint(sourceFinish) ? null : assetRoutingBasePaint()?.finish_id);
  const entry = (partFinish ? sourceFinishMaterialRow(sourceFinish) : finishMaterialRow(code))?.orange_peel;
  const strength = Number(entry?.strength);
  const map = entry && Number.isFinite(strength) && strength > 0 ? finishTextureView(entry) : null;
  if (!map) return look;
  look.map = map;
  look.scale = Math.max(0.0, Math.min(4.0, strength * ORANGE_PEEL_SCALE_PER_STRENGTH));
  return look;
}

// 仕上げの模様・光り方・凹凸の画像（BC のまま受け取る。file → Texture）と、UV・繰り返しごとの見え方。
const finishTextures = new Map();
const finishTextureViews = new Map();
let finishWhiteTexture = null;
function finishTextureView(entry, whiteFallback = false) {
  if (!entry) return null;
  const file = String(entry.file || '');
  const texture = whiteFallback ? (finishWhiteTexture ||= (() => {
    const white = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1, THREE.RGBAFormat);
    white.name = 'lo4fh6-finish-white';
    white.needsUpdate = true;
    return white;
  })()) : finishTextures.get(file);
  if (!texture) return null;
  const channel = Number(entry.uv_channel) === 0 ? 0 : 1;
  const repeat = Array.isArray(entry.repeat) && entry.repeat.length >= 2 && entry.repeat.every(v => Number(v) > 0)
    ? [Number(entry.repeat[0]), Number(entry.repeat[1])] : [1, 1];
  const key = `${whiteFallback ? 'white' : file}:${channel}:${repeat.join('x')}`;
  if (!finishTextureViews.has(key)) {
    const view = trackTexture(texture.clone());
    view.channel = channel;
    view.wrapS = THREE.RepeatWrapping;
    view.wrapT = THREE.RepeatWrapping;
    view.repeat.set(repeat[0], repeat[1]);
    view.needsUpdate = true;
    finishTextureViews.set(key, view);
  }
  return finishTextureViews.get(key);
}

// 仕上げの画像を先に読む（材質の作成は同期のため）。読めない画像は数えて、画像なしで描く。
async function preloadFinishTextures() {
  const finishes = renderContract?.finish_materials?.finishes || {};
  const wanted = new Map();
  for (const row of Object.values(finishes)) {
    for (const [key, color] of [['pattern', true], ['rmao', false], ['normal', false], ['orange_peel', false], ['weave', false]]) {
      const entry = row?.[key];
      const file = String(entry?.file || '');
      if (file.endsWith('.swatch') && entry.swatch && !finishTextures.has(file)) wanted.set(file, [entry.swatch, color]);
    }
  }
  await Promise.all([...wanted].map(async ([file, [desc, color]]) => {
    try {
      finishTextures.set(file, await loadBodyTrimSwatchTexture(desc, color));
    } catch (error) {
      if (viewerDisposed) throw error;
      sourceBodyTrimTextureFailures += 1;
    }
  }));
  if (wanted.size) {
    viewerEvent('finish-textures-loaded', String(wanted.size),
      {requested: wanted.size, loaded: [...wanted.keys()].filter(file => finishTextures.has(file)).length});
  }
}

function boundedMaterialValue(value, fallback) {
  const numeric = Number(value);
  return Number.isFinite(numeric) ? Math.max(0.0, Math.min(1.0, numeric)) : fallback;
}

function roughnessFromFh6Shift(value, fallback = 0.42) {
  const shift = Number(value);
  if (!Number.isFinite(shift)) return fallback;
  if (shift <= -0.95) return 0.08;
  if (shift <= -0.75) return 0.20;
  if (shift <= -0.55) return 0.32;
  if (shift <= -0.35) return 0.50;
  return fallback;
}

function legacySafeBasePaintCandidate(basePaint) {
  const materialName = String(basePaint?.material_name || '').toLowerCase();
  const shaderFamily = String(basePaint?.shader_family || '').toLowerCase();
  const roughnessShift = Number(basePaint?.roughness_shift);
  const candidate = {
    roughness: 0.42,
    metalness: 0.04,
    env_map_intensity: 1.0,
    clearcoat: 0.35,
    clearcoat_roughness: 0.25,
    base_clearcoat_scale_home_soft: 0.22,
  };

  if (['car_carbonfiber', 'car_carbonfiber_user'].includes(shaderFamily)) {
    candidate.roughness = materialName.includes('matte') ? 0.50 : 0.24;
    candidate.metalness = materialName.includes('kevlar') ? 0.80 : 0.20;
    candidate.env_map_intensity = 1.15;
    candidate.clearcoat = 1.0;
    candidate.clearcoat_roughness = materialName.includes('matte') ? 0.60 : 0.0;
  } else if (['car_standard', 'car_standard_user'].includes(shaderFamily)) {
    const metalSurface = /^(aluminum|brass|chromium|copper|gold|steel|damascus|galvanized)/.test(materialName);
    candidate.roughness = roughnessFromFh6Shift(roughnessShift, 0.42);
    candidate.metalness = metalSurface ? 1.0 : 0.05;
    candidate.env_map_intensity = metalSurface ? 1.45 : 1.10;
    candidate.clearcoat = 0.0;
    candidate.clearcoat_roughness = 0.0;
  } else if (['car_automotive_paint', 'car_automotive_paint_user', 'car_candy_paint', 'car_candy_paint_user', 'car_glitter_paint', 'car_glitter_paint_user'].includes(shaderFamily)) {
    candidate.roughness = materialName.includes('matte') ? 0.51
      : materialName.includes('semigloss') ? 0.44
        : materialName.includes('polished') ? 0.30
          : roughnessFromFh6Shift(roughnessShift, 0.30);
    candidate.metalness = 0.06;
    candidate.env_map_intensity = /(metallic|glitter|candy|prismacolor|zinc)/.test(materialName) ? 1.30 : 1.20;
    candidate.clearcoat = materialName === 'zinc' ? 0.0 : 1.0;
    candidate.clearcoat_roughness = materialName.includes('matte') ? 0.60
      : materialName.includes('semigloss') ? 0.40 : 0.0;
  }

  // r143以前のキャッシュでもXbox参照の2材質を保全する。
  // AluminumBrushedのR=0.32を公開判定用の確認点とし、
  // 厳密な外観一致は公開後の追加研究事項として区別する。
  if (materialName === 'aluminumbrushed') {
    Object.assign(candidate, {
      roughness: 0.32,
      metalness: 1.0,
      env_map_intensity: 1.70,
      clearcoat: 1.0,
      clearcoat_roughness: 0.06,
      base_clearcoat_scale_home_soft: 0.62,
    });
  } else if (materialName === 'aluminumpolished') {
    Object.assign(candidate, {
      roughness: 0.0,
      metalness: 1.0,
      env_map_intensity: 1.32,
      clearcoat: 1.0,
      clearcoat_roughness: 0.0,
      base_clearcoat_scale_home_soft: 0.22,
    });
  }
  return candidate;
}

function basePaintViewerCandidate(basePaint = assetRoutingBasePaint()) {
  const explicit = basePaint?.viewer_candidate || {};
  // 新契約はゲーム原本由来の候補を直接保持する。
  // 旧キャッシュは材質識別子とShader系統のみを保持するため、
  // 同じ範囲制限のある互換候補を導出し、明示された契約値を優先する。
  return {
    ...legacySafeBasePaintCandidate(basePaint),
    ...explicit,
  };
}

// ラメ・メタリックの塗装（MetallicGlitterPaint・MetallicPaint など、シェーダー car_glitter_paint_user・
// car_automotive_paint_user）の第 2 色（ラメの色）。2026-11-18〜19。
// ゲームの材質は、ユーザーの色を使うとき第 1 色を地の色（PaintColor）、第 2 色をラメの色（FlakeColor）にする
// （UserColorSwitch が真、入れ替えとツートンの角度の切り替えが偽）。
// Xbox 版 FH6 の画面（Car 3414 の拡大）では、塗装が見えている所は「暗い金色の地に、金色の小さな粒がまばらに光る」。
// そこで 2 つを重ねる。
// (1) 目に見えないほど細かい粒の平均の色：地の色を第 2 色へ「ラメの量 × 強さ × FLAKE_TINT_PER_COVERAGE」の割合で寄せる。
//     割合は 3414 の Xbox 版の画面で、テープ（塗装が見えている所）の明るさが周りの黄色の約 0.35（直線の明るさで約 0.1）
//     だったことから、第 1 色 #171616・第 2 色 #cb992d で約 0.28（ラメの量 0.5）とした（Viewer の撮影の照明で比 0.3 前後）。
// (2) 近くで見える光る粒：車体の表面を細かい升に分け、一部の升を粒にして、粒ごとに少し傾けた向きで環境の映り込みを足す
//     （反射の光なので明るい環境ほど目立つ）。粒が画素より小さいときは平均の明るさで足す（ちらつきを防ぐ）。
//     粒は塗装が見えている所で強く、ステッカーの上では弱い（Xbox 版の拡大で、黄色のステッカーの上の粒は控えめ）。
// メタリックも同じ形で描く（粒を塗装が見えている所に絞ってからは、見本と合う：1500 のシャンパン色、4222 の紫寄り、
// 4164 の明るい銀色）。入れ替えは対象にしない。ツートン（角度の切り替え）は 2026-11-29 から原本の式で描く（basePaintFlakeColors）。
// 部品ごとの仕上げ（source-finish-pbr.mjs）では、その部品の記録の第 2 色で描く（2467 の赤、3953 の緑）。
const FLAKE_TINT_PER_COVERAGE = 0.55;
const FLAKE_CELLS_PER_UNIT = 650.0;
const FLAKE_FRACTION_PER_COVERAGE = 0.3;
const FLAKE_STRENGTH = 2.5;
const FLAKE_TILT = 0.6;
function basePaintFlakeLayer(basePaint = assetRoutingBasePaint()) {
  const family = String(basePaint?.shader_family || '').toLowerCase();
  if (!['car_glitter_paint', 'car_glitter_paint_user', 'car_automotive_paint', 'car_automotive_paint_user'].includes(family)) {
    return null;
  }
  const params = basePaint?.game_material_parameters || {};
  if (params.user_color_enabled !== true) return null;
  if (params.user_color_swap_primary_secondary === true) return null;
  // 切り替えを持たない古い目録では、ツートンを名前で見分けて外す（ラメの色を決められない）。
  if (params.user_color_flop_switch1 === undefined && /^twotone/i.test(String(basePaint?.material_name || ''))) return null;
  const coverage = Number(params.flake_coverage);
  if (!Number.isFinite(coverage) || coverage <= 0.0) return null;
  const glitter = Number.isFinite(Number(params.glitter_intensity))
    ? Math.max(0.0, Math.min(2.0, Number(params.glitter_intensity))) : 1.0;
  const roughness = Number.isFinite(Number(params.flake_roughness))
    ? Math.max(0.02, Math.min(1.0, Number(params.flake_roughness))) : 0.3;
  const colors = basePaintFlakeColors(basePaint);
  if (!colors) return null;
  const fraction = Math.max(0.0, Math.min(1.0, Math.min(1.0, coverage) * FLAKE_FRACTION_PER_COVERAGE));
  if (fraction <= 0.0 || glitter <= 0.0) return null;
  const tint = Math.max(0.0, Math.min(0.9, Math.min(1.0, coverage) * Math.min(1.0, glitter) * FLAKE_TINT_PER_COVERAGE));
  const aniso = flakeAnisoGlitter(family, params, roughness);
  return {color: colors.color, flopColor: colors.flopColor, flopPower: colors.flopPower,
    fraction, strength: glitter * FLAKE_STRENGTH, roughness, tint, hex: colors.hex,
    anisoAmount: aniso ? aniso.amount : 0.0, anisoGate: aniso ? aniso.gate : 0.0, anisoGain: aniso ? glitter : 0.0};
}

// ラメの粒の向きで直接の光を映す（2026-12-06）。原本のシェーダーの DXIL（car_automotive_paint_user・car_glitter_paint_user の
// CarLightScenario）では、粒の法線の傾き（1−N·粒）を量で割った値 s（0〜1）だけ、直接の光の映り込みの法線を粒の向きへ
// 曲げる（法線＝粒の向き×s＋N×√(1−s²)）。遠くでは距離で 0 へ弱まる（ページでは粒が画素より小さいと弱める）。
//   car_automotive_paint_user：AnisoGlitterBool が真のときだけ。量は 0.6（1.6667 を掛ける形）、さらに粗さが 0.4 以下で 1・
//     0.7 で 0 の係数と 0.99 を掛ける。真の材質は MetallicPaint・HighFlake・LowFlake（ツートンは偽）。
//   car_glitter_paint_user：切り替えなしで常に。量は材質の AnisoAmount_floatVal、係数は 0.995。
// 値の無い古い目録・ほかの系統は null（今までどおり、直接の光の粒は描かない）。
const AUTOMOTIVE_ANISO_GLITTER_AMOUNT = 0.6;
function flakeAnisoGlitter(family, params, roughness) {
  if (family === 'car_automotive_paint_user') {
    if (params.aniso_glitter !== true) return null;
    const gate = Math.max(0.0, Math.min(1.0, (0.7 - roughness) / 0.3)) * 0.99;
    return gate > 0.0 ? {amount: AUTOMOTIVE_ANISO_GLITTER_AMOUNT, gate} : null;
  }
  if (family === 'car_glitter_paint_user') {
    const amount = Number(params.aniso_amount);
    return Number.isFinite(amount) && amount > 0.0 ? {amount: Math.max(0.01, Math.min(4.0, amount)), gate: 0.995} : null;
  }
  return null;
}

// ラメの色と、見る角度で移る先の色（2026-11-29）。原本のシェーダー car_automotive_paint_user の DXIL の式：
//   ラメの元の色＝UserColorFlopSwitch1 が真なら第 1 色（P）、偽なら第 2 色（S）（UserColorSwitch が真のとき）。
//   ColorFlopSwitchBool が真なら、ラメの色も地の色と同じ重みで 2 色目へ移る：
//     ラメの色＝mix(2 色目, ラメの元の色, pow(smoothstep(0, 1, saturate(N·V)), GlancingFlopPower))
//   2 色目は UserColorFlopSwitch2 が真なら S、偽なら材質の GlancingFlopColor（地の色の 2 色目と同じ値）。
// メタリック（切り替えがすべて偽）は今までどおり S で、角度で変わらない。ツートン（すべて真）は P から S へ移り、
// 地の色と同じ色になる。角度の色の値が無い・読めなければ、角度で変えない。
function basePaintFlakeColors(basePaint) {
  const params = basePaint?.game_material_parameters || {};
  const usable = hex => /^#[0-9a-fA-F]{8}$/.test(hex) && hex.slice(-2).toLowerCase() !== '00';
  const primary = String(basePaint?.primary_color_rgba_hex || '');
  const secondary = String(basePaint?.secondary_color_rgba_hex || '');
  const hex = params.user_color_flop_switch1 === true ? primary : secondary;
  if (!usable(hex)) return null;
  const flop = params.color_flop_switch === true
    || (params.color_flop_switch === undefined
        && (params.user_color_flop_switch1 === true || params.user_color_flop_switch2 === true));
  let flopColor = null;
  if (flop && params.user_color_flop_switch2 === true) {
    if (usable(secondary)) flopColor = new THREE.Color(secondary.slice(0, 7));
  } else if (flop) {
    const rgb = params.glancing_flop_color;
    if (Array.isArray(rgb) && rgb.length >= 3 && rgb.slice(0, 3).every(value => Number.isFinite(Number(value)))) {
      flopColor = new THREE.Color(Number(rgb[0]), Number(rgb[1]), Number(rgb[2]));
    }
  }
  return {color: new THREE.Color(hex.slice(0, 7)), flopColor, flopPower: materialFlopPower(params), hex};
}

// 工場出荷色（メーカーの純正色、car_automotive_paint）の 2 つの層（2026-11-30）。原本のシェーダーの式：
//   ラメの量 c＝FlakeCoverage×(1−ステッカー)。拡散＝(1−c)×PaintColor、映り込みの F0＝c×FlakeColor（Schlick）、
//   映り込みの粗さ＝FlakeRoughness。UserColorOverride が真なら両方とも使う人の色（ここでは扱わない）。
// three.js の材質では、金属度を c、金属の側の色を FlakeColor、拡散を (1−c)×PaintColor にして表す（拡散と映り込みの
// 重みが原本と同じ形になる）。ただし原本の値をそのまま使うと、Viewer の照明では暗く沈む（#180）。そこで
// 2 つの層の明るさを、色の表の見本の色（Viewer の今までの地の色）の明るさにそろえる倍率 s を掛ける：
//   s＝輝度(見本の色)÷輝度((1−c)×PaintColor＋c×FlakeColor)（FACTORY_METAL_SCALE_MIN〜MAX に収める）。
// 一様な環境なら拡散と映り込みの明るさはほぼ同じなので、平均の明るさは今までの色のままで、明るい所を映す面は明るく、
// 暗い所を映す面は深い色になる（メタリックらしい深さ）。色合いは原本の PaintColor・FlakeColor から決まる。
// カメレオン（ColorFlopSwitch）は、地の色とラメの色の両方を同じ重みで GlancingFlopColor へ移す（原本の式）。
const FACTORY_METAL_SCALE_MIN = 0.25;
const FACTORY_METAL_SCALE_MAX = 4.0;
// 工場出荷色の 2 つの層の倍率 s の範囲（2026-12-23）。車体（先頭の項目）は今までどおり見本の色の明るさにそろえる。
// 先頭でない項目（Stripes・Body_SecondaryColor・Trim1 等）の見本の色は、材質と合わない物が多い：全車の 1921 項目のうち
// 1464 項目で、見本の色の明るさ÷材質の明るさが 0.8〜1.25 の外（2992 の Stripes の smoke_solid_for は見本 #e3e2e2 で 1.64 倍、
// 1108 の Stripes の oxford_white_solid_for は見本が黒）。ゲームは UserColorOverride が偽なら見本の色を使わず、材質の値で
// 描く。そこで先頭でない項目の部品は s を 1 に固定する。2992 のドア・ボンネットの丸が白く明るすぎたのを直した
// （ゲームの見本：2026-12-23 の利用者の 2 枚。丸は車体と同じように映り込み、ドアの丸はくすんだ色）。
function factoryMetalScaleRange(manufacturerSlot) {
  return manufacturerSlot ? [1.0, 1.0] : [FACTORY_METAL_SCALE_MIN, FACTORY_METAL_SCALE_MAX];
}
function basePaintFactoryMetalLayer(basePaint = assetRoutingBasePaint()) {
  if (String(basePaint?.shader_family || '').toLowerCase() !== 'car_automotive_paint') return null;
  const params = basePaint?.game_material_parameters || {};
  if (params.user_color_override !== false) return null;
  const rgb = value => Array.isArray(value) && value.length >= 3
    && value.slice(0, 3).every(item => Number.isFinite(Number(item)))
    ? new THREE.Color(...value.slice(0, 3).map(item => Math.max(0.0, Math.min(1.0, Number(item))))) : null;
  const paint = rgb(params.paint_color);
  const flake = rgb(params.flake_color);
  const coverage = Number(params.material_flake_coverage);
  if (!paint || !flake || !Number.isFinite(coverage)) return null;
  const roughness = Number(params.material_flake_roughness);
  return {
    paintColor: paint,
    flakeColor: flake,
    coverage: Math.max(0.0, Math.min(1.0, coverage)),
    roughness: Number.isFinite(roughness) ? Math.max(0.0525, Math.min(1.0, roughness)) : 0.4,
  };
}

// 金属の車体の塗装の明るさの下限（地の色に掛ける環境光の倍率）。
const METAL_AMBIENT_FLOOR = 0.25;

// 地の塗装のシェーダーが上塗り（クリア）の層を持たないか（2026-12-06）。原本の car_standard_user（AluminumBrushed・
// AluminumPolished などの金属の仕上げ）・car_standard は、ShaderBin に ClearCoat の引数が無く、DXIL でも映り込みの
// 立方体の画像を同じ向きで 2 回引くだけ（car_automotive_paint にある上塗りの層の別の向きの 3 回目が無い。2026-12-06 の
// Xbox の色の調べ）。金属の映り込みは
// 地の色（金属度 1 なら塗装の色）だけで、白い上塗りの映り込みは重ならない。ステッカーの所も上塗りは無い（金属度は
// 原本どおり 0 のまま。11-28 の試しのようにステッカーを金属にはしない＝白いステッカーは白いまま）。
// 研究の上塗りの確かめ（asset_routing_clearcoat）等の診断の表示は今までどおり。
function basePaintHasNoClearcoatLayer(basePaint, profile) {
  if (profile !== 'asset_routing') return false;
  return ['car_standard', 'car_standard_user'].includes(String(basePaint?.shader_family || '').toLowerCase());
}

// 2 色の仕上げ（ツートン：UserColorFlopSwitch1/2Bool、MaterialBin の GlancingFlopColor が 2 色目）。
// 原本のシェーダー（car_automotive_paint(_user) の DXIL、2026-11-29 に逆アセンブルで確認）の式：
//   色＝mix(2 色目, 地の色, pow(smoothstep(0, 1, saturate(N·V)), GlancingFlopPower))
// つまり 2 色目の重み＝1−pow(smoothstep(N·V), 指数)。強さの係数は無い（1）。指数は材質の値（ツートンは 3.0）。
const FLOP_STRENGTH = 1.0;
const FLOP_POWER = 2.0;  // 材質に指数が無いときだけ使う
function basePaintFlopLayer(basePaint = assetRoutingBasePaint()) {
  const family = String(basePaint?.shader_family || '').toLowerCase();
  if (!['car_automotive_paint', 'car_automotive_paint_user', 'car_glitter_paint', 'car_glitter_paint_user'].includes(family)) {
    return null;
  }
  const chameleon = basePaintChameleonFlopLayer(basePaint);
  if (chameleon) return chameleon;
  const params = basePaint?.game_material_parameters || {};
  const secondaryHex = String(basePaint?.secondary_color_rgba_hex || '');
  const secondaryUsable = /^#[0-9a-fA-F]{8}$/.test(secondaryHex) && secondaryHex.slice(-2).toLowerCase() !== '00';
  // 原本の式（car_automotive_paint_user の DXIL、2026-11-29 の調べ）：角度で変わるかは ColorFlopSwitchBool だけで決まり、
  // 2 色目は UserColorFlopSwitch2 が真なら第 2 色（S）、偽なら材質の GlancingFlopColor（2026-12-06 に合わせた。以前は
  // 切り替えのどちらかが真のときだけ変え、2 色目をいつも S にしていた。ツートン 3 材質は 4 つとも真なので結果は同じ）。
  if (params.color_flop_switch === true) {
    if (params.user_color_flop_switch2 === true) {
      if (!secondaryUsable) return null;
      return {color: new THREE.Color(secondaryHex.slice(0, 7)), strength: FLOP_STRENGTH, power: materialFlopPower(params),
        hex: secondaryHex};
    }
    const rgb = params.glancing_flop_color;
    if (!Array.isArray(rgb) || rgb.length < 3 || !rgb.slice(0, 3).every(value => Number.isFinite(Number(value)))) return null;
    const color = new THREE.Color(Number(rgb[0]), Number(rgb[1]), Number(rgb[2]));
    return {color, strength: FLOP_STRENGTH, power: materialFlopPower(params), hex: '#' + color.getHexString() + 'ff'};
  }
  if (params.color_flop_switch === false) return null;
  // ColorFlopSwitchBool の値が無い古い目録は今までどおり（切り替えのどちらかが真、または名前がツートンなら S へ）。
  const flop = params.user_color_flop_switch1 === true || params.user_color_flop_switch2 === true
    || (params.user_color_flop_switch1 === undefined && /^twotone/i.test(String(basePaint?.material_name || '')));
  if (!flop || !secondaryUsable) return null;
  return {color: new THREE.Color(secondaryHex.slice(0, 7)), strength: FLOP_STRENGTH, power: materialFlopPower(params),
    hex: secondaryHex};
}

// カメレオン塗装（2026-11-29）。メーカーの塗装（car_automotive_paint。CascadeIndigoChameleon・Midnight Purple 等）は、
// 材質の ColorFlopSwitchBool が真なら、見る角度が浅いほど材質の GlancingFlopColor（線形の RGB）へ移る。
// 重みは 2 色の仕上げと同じ原本の式（1−pow(smoothstep(N·V), 指数)）で、指数は材質の GlancingFlopPower（0.8〜5）。
// 使う人の色の角度の切り替え（UserColorFlopSwitch1/2）を持つ系統（ツートン等）は対象外（第 2 色で決める）。
function basePaintChameleonFlopLayer(basePaint) {
  if (String(basePaint?.shader_family || '').toLowerCase() !== 'car_automotive_paint') return null;
  const params = basePaint?.game_material_parameters || {};
  if (params.color_flop_switch !== true
      || params.user_color_flop_switch1 !== undefined || params.user_color_flop_switch2 !== undefined) return null;
  const rgb = params.glancing_flop_color;
  if (!Array.isArray(rgb) || rgb.length < 3 || !rgb.slice(0, 3).every(value => Number.isFinite(Number(value)))) return null;
  const color = new THREE.Color(Number(rgb[0]), Number(rgb[1]), Number(rgb[2]));
  return {color, strength: FLOP_STRENGTH, power: materialFlopPower(params), hex: '#' + color.getHexString() + 'ff'};
}

// 角度の指数（材質の GlancingFlopPower）。無い・数でなければ FLOP_POWER。
function materialFlopPower(params) {
  return Number.isFinite(Number(params?.glancing_flop_power))
    ? Math.max(0.25, Math.min(8.0, Number(params.glancing_flop_power))) : FLOP_POWER;
}

// ホイールの 2 色の仕上げ（2026-11-29）。ホイールの記録の仕上げ（finish_material）は車体の地の塗装と同じ形
// （shader_family・切り替え・2 色目）なので、車体と同じ basePaintFlopLayer で決める。2 色目は記録の第 2 色。
function wheelRecordFlopLayer(group) {
  const record = renderContract?.wheel_paint_colors?.groups?.[group];
  if (!record || record.primary_color_enabled !== true || record.secondary_color_enabled !== true) return null;
  const finish = record.finish_material;
  if (!finish || typeof finish !== 'object') return null;
  const layer = basePaintFlopLayer({...finish, secondary_color_rgba_hex: record.secondary_color_rgba_hex});
  // ホイールの重みは今までの近似（強さ 0.78×(1−N·V)^2）のまま（2026-11-29）。車体の塗装の式（原本の DXIL）を当てると、
  // Car 1398 のホイールの正面まで 2 色目になり、ゲームのサムネイル（正面は 1 色目、縁だけ 2 色目）から離れた。
  // ホイールのシェーダーは読んでいない。
  return layer ? {...layer, strength: WHEEL_FLOP_STRENGTH, power: WHEEL_FLOP_POWER} : null;
}
const WHEEL_FLOP_STRENGTH = 0.78;
const WHEEL_FLOP_POWER = 2.0;

// ホイールの材質は車体のシェーダー（lo4Flop の uniform）と別の作りなので、three.js の標準の材質の断片に足す。
// 法線の段（normal_fragment_maps）の後で、見る角度が浅いほど 2 色目へ寄せる（車体と同じ式。光の計算の前）。
// 前に付いていた onBeforeCompile（原本ホイールの α だけの置き換え等）は先に呼ぶ。
// タイヤの凹凸（2026-11-29）。Legacy のタイヤの材質は、原本の高さの画像（R）と視差の強さを GLB の材質の extras に持つ。
// 法線を引く UV を、見る方向へ高さの分だけずらし（層を刻んで当たる所を探す）、光の方向へ少し上って自分の影を求める。
// 段数は画質の段で変える（軽量は描かない）。強さが原本に無いときは 0.03。影は地の色に掛ける近似。
const TIRE_RELIEF_STEPS = {minimum: [0, 0], standard: [8, 2], high: [16, 4], reference: [32, 8]};
const TIRE_RELIEF_MAX_LAYERS = 32;
const TIRE_RELIEF_MAX_SHADOW_STEPS = 8;
const TIRE_RELIEF_DEFAULT_STRENGTH = 0.03;
const TIRE_RELIEF_SHADOW_AMOUNT = 0.6;
// 画質の段を変えたら次の描画から段数が変わる（uniform の値を描くたびに読む）
const tireReliefLayersUniform = {get value() { return (TIRE_RELIEF_STEPS[renderQuality] || TIRE_RELIEF_STEPS.standard)[0]; }};
const tireReliefShadowUniform = {get value() { return (TIRE_RELIEF_STEPS[renderQuality] || TIRE_RELIEF_STEPS.standard)[1]; }};
// 高さの画像（原本の SHA → 画像）。GLB を読んだ後に tireReliefPlugin が入れる。
const tireReliefHeightTextures = new Map();
const TIRE_RELIEF_TEXTURE_LIMIT = 32;

// GLTFLoader の拡張：材質の extras にある高さの画像の番号から画像を作っておく（材質の欄には付けない）。
function tireReliefPlugin(parser) {
  return {
    name: 'LO4FH6_tire_relief',
    async afterRoot() {
      const materials = parser.json.materials || [];
      for (const definition of materials) {
        const extras = definition?.extras || {};
        const index = extras.lo4fh6_tire_relief_height_texture;
        const sha = String(extras.source_tire_relief_height_swatch_sha256 || '');
        if (!Number.isInteger(index) || !/^[0-9a-f]{64}$/.test(sha) || tireReliefHeightTextures.has(sha)) continue;
        const texture = await parser.getDependency('texture', index).catch(() => null);
        if (!texture) continue;
        tireReliefHeightTextures.set(sha, texture);
        while (tireReliefHeightTextures.size > TIRE_RELIEF_TEXTURE_LIMIT) {
          tireReliefHeightTextures.delete(tireReliefHeightTextures.keys().next().value);
        }
      }
    },
  };
}

function installTireRelief(material) {
  if (!material || material.userData?.lo4TireReliefInstalled === true || !material.normalMap) return false;
  const height = tireReliefHeightTextures.get(String(material.userData?.source_tire_relief_height_swatch_sha256 || ''));
  if (!height) return false;
  const rawStrength = Number(material.userData?.lo4fh6_tire_relief_parallax_strength);
  const strength = material.userData?.lo4fh6_tire_relief_parallax_strength !== null
    && Number.isFinite(rawStrength) && rawStrength > 0 ? rawStrength : TIRE_RELIEF_DEFAULT_STRENGTH;
  const prevCompile = material.onBeforeCompile;
  const prevKey = typeof material.customProgramCacheKey === 'function' ? String(material.customProgramCacheKey()) : '';
  material.onBeforeCompile = (shader, renderer) => {
    if (typeof prevCompile === 'function') prevCompile.call(material, shader, renderer);
    shader.uniforms.lo4TireHeight = {value: height};
    shader.uniforms.lo4TireReliefStrength = {value: strength};
    shader.uniforms.lo4TireReliefLayers = tireReliefLayersUniform;
    shader.uniforms.lo4TireReliefShadowSteps = tireReliefShadowUniform;
    const reliefFunctions = `uniform sampler2D lo4TireHeight;
uniform float lo4TireReliefStrength;
uniform int lo4TireReliefLayers;
uniform int lo4TireReliefShadowSteps;
float lo4TireH(vec2 uv, vec2 dx, vec2 dy) { return textureGrad(lo4TireHeight, uv, dx, dy).r; }
vec2 lo4TireRay(vec3 d) { return lo4TireReliefStrength * d.xy / max(d.z, 0.25); }
vec2 lo4TireReliefUv(vec2 uv, mat3 frame, vec3 viewDir, vec3 lightDir, out float lightVisibility) {
  vec2 dx = dFdx(uv);
  vec2 dy = dFdy(uv);
  lightVisibility = 1.0;
  float layers = float(lo4TireReliefLayers);
  vec2 viewRay = lo4TireRay(transpose(frame) * viewDir);
  vec2 top = uv + 0.5 * viewRay;
  float previousGap = 1.0 - lo4TireH(top, dx, dy);
  float depth = 0.0;
  for (int layer = 1; layer <= ${TIRE_RELIEF_MAX_LAYERS}; ++layer) {
    if (layer > lo4TireReliefLayers || previousGap <= 0.0) break;
    depth = float(layer) / layers;
    float gap = 1.0 - depth - lo4TireH(top - depth * viewRay, dx, dy);
    if (gap <= 0.0) { depth -= (-gap / (previousGap - gap)) / layers; break; }
    previousGap = gap;
  }
  vec2 hit = top - depth * viewRay;
  vec2 lightRay = lo4TireRay(transpose(frame) * lightDir);
  float obstruction = 0.0;
  for (int stepIndex = 1; stepIndex <= ${TIRE_RELIEF_MAX_SHADOW_STEPS}; ++stepIndex) {
    if (stepIndex > lo4TireReliefShadowSteps) break;
    float rise = depth * float(stepIndex) / float(lo4TireReliefShadowSteps);
    obstruction = max(obstruction, lo4TireH(hit + rise * lightRay, dx, dy) - (1.0 - depth + rise));
  }
  lightVisibility = 1.0 - smoothstep(0.02, 0.25, obstruction);
  return hit;
}
`;
    const maps = THREE.ShaderChunk.normal_fragment_maps.replaceAll('vNormalMapUv', 'lo4ReliefUv');
    shader.fragmentShader = reliefFunctions + shader.fragmentShader.replace('#include <normal_fragment_maps>',
      'vec2 lo4ReliefUv = vNormalMapUv;\nfloat lo4ReliefLight = 1.0;\n'
      + '#ifdef USE_NORMALMAP_TANGENTSPACE\n'
      + 'if (lo4TireReliefLayers > 0) lo4ReliefUv = lo4TireReliefUv(vNormalMapUv, tbn, normalize(vViewPosition), normalize(vec3(0.3, 0.8, 0.5)), lo4ReliefLight);\n'
      + '#endif\n' + maps
      + `\ndiffuseColor.rgb *= mix(1.0, lo4ReliefLight, ${TIRE_RELIEF_SHADOW_AMOUNT.toFixed(2)});`);
  };
  material.customProgramCacheKey = () => prevKey + '|lo4-tire-relief-v1';
  material.userData.lo4TireReliefInstalled = true;
  material.needsUpdate = true;
  return true;
}

// タイヤの線（新品のトレッドの円周の色の線）。原本 car_tires_pg の PS と同じ式：UnqiueMasks（複合の段が roughnessMap に
// 付けた画像）の B が 0.25・0.5・0.75 に近い所を、重み 1-saturate(|B-段|/0.07) で地の色から順に線 1・2・3 の色へ混ぜる。
// 色は材質の extras の lo4fh6_tire_line_colors（線形の RGB、MatI → ShaderBin の既定）。凹凸の視差があれば同じずらしで読み、
// 凹凸の自分の影も同じだけ掛ける。止まった新品のタイヤとして、回転のぼかし・摩耗・泥・雪の項は 0 とする。
// トレッドの両端で消す項（TEXCOORD0.y）は入れる。
const TIRE_LINE_STEP_WIDTH = 0.07;
// 法線だけの経路のトレッドは、マスクを材質の欄に付けず extras の texture の番号で渡す（原本の SHA → 画像）。
// 同じ車の差し替えでは持ち越し、別の車への入れ替えで外す（persistentPageResources・dropCarTextureCaches）。
const tireLineMaskTextures = new Map();
const TIRE_LINE_MASK_TEXTURE_LIMIT = 32;

// GLTFLoader の拡張：材質の extras にある線の段のマスクの番号から画像を作っておく（材質の欄には付けない）。
function tireLineMaskPlugin(parser) {
  return {
    name: 'LO4FH6_tire_line_mask',
    async afterRoot() {
      for (const definition of parser.json.materials || []) {
        const extras = definition?.extras || {};
        const index = extras.lo4fh6_tire_line_mask_texture;
        const sha = String(extras.source_tire_line_mask_swatch_sha256 || '');
        if (!Number.isInteger(index) || !/^[0-9a-f]{64}$/.test(sha) || tireLineMaskTextures.has(sha)) continue;
        const texture = await parser.getDependency('texture', index).catch(() => null);
        if (!texture) continue;
        tireLineMaskTextures.set(sha, texture);
        while (tireLineMaskTextures.size > TIRE_LINE_MASK_TEXTURE_LIMIT) {
          tireLineMaskTextures.delete(tireLineMaskTextures.keys().next().value);
        }
      }
    },
  };
}

function installTireLines(material) {
  if (!material || material.userData?.lo4TireLinesInstalled === true) return false;
  // マスク：複合の経路は roughnessMap（同じ UnqiueMasks）、法線だけの経路は extras で渡した画像を法線の UV で引く
  const separateMask = material.roughnessMap ? null
    : tireLineMaskTextures.get(String(material.userData?.source_tire_line_mask_swatch_sha256 || ''));
  if (!material.roughnessMap && !(separateMask && material.normalMap)) return false;
  const rows = material.userData?.lo4fh6_tire_line_colors;
  if (!Array.isArray(rows) || rows.length !== 3
      || !rows.every(row => Array.isArray(row) && row.length >= 3
        && row.slice(0, 3).every(value => Number.isFinite(Number(value)) && Number(value) >= 0))) return false;
  const colors = rows.map(row => new THREE.Vector3(Number(row[0]), Number(row[1]), Number(row[2])));
  // 原本の UV（TEXCOORD0）の v は、マスクの UV を UniqueMapTiling の v で割った値（法線・マスクの UV は TEXCOORD0×繰り返し）
  const tiling = material.userData?.source_unique_map_tiling;
  const tileV = Array.isArray(tiling) && Number.isFinite(Number(tiling[1])) && Math.abs(Number(tiling[1])) > 1e-6
    ? Number(tiling[1]) : 1;
  const prevCompile = material.onBeforeCompile;
  const prevKey = typeof material.customProgramCacheKey === 'function' ? String(material.customProgramCacheKey()) : '';
  material.onBeforeCompile = (shader, renderer) => {
    if (typeof prevCompile === 'function') prevCompile.call(material, shader, renderer);
    shader.uniforms.lo4TireLine1 = {value: colors[0]};
    shader.uniforms.lo4TireLine2 = {value: colors[1]};
    shader.uniforms.lo4TireLine3 = {value: colors[2]};
    if (separateMask) shader.uniforms.lo4TireLineMask = {value: separateMask};
    const relief = shader.fragmentShader.includes('lo4ReliefUv');
    const sample = separateMask
      ? `texture2D(lo4TireLineMask, ${relief ? 'lo4ReliefUv' : 'vNormalMapUv'}).b`
      : `texture2D(roughnessMap, vRoughnessMapUv${relief ? ' + (lo4ReliefUv - vNormalMapUv)' : ''}).b`;
    const block = (separateMask ? '#ifdef USE_NORMALMAP\n' : '#ifdef USE_ROUGHNESSMAP\n')
      + `float lo4LineB = ${sample};\n`
      + `vec3 lo4LineW = vec3(1.0) - clamp(abs(vec3(lo4LineB) - vec3(0.25, 0.5, 0.75)) * ${(1 / TIRE_LINE_STEP_WIDTH).toFixed(6)}, 0.0, 1.0);\n`
      // 原本の PS は線の重みに saturate(10-20|TEXCOORD0.y-0.5|) を掛ける（トレッドの両端 5% で消す）。視差でずらす前の UV で求める
      + `lo4LineW *= clamp(10.0 - 20.0 * abs(${separateMask ? 'vNormalMapUv' : 'vRoughnessMapUv'}.y / ${tileV.toFixed(6)} - 0.5), 0.0, 1.0);
`
      + `float lo4LineShade = ${relief ? `mix(1.0, lo4ReliefLight, ${TIRE_RELIEF_SHADOW_AMOUNT.toFixed(2)})` : '1.0'};\n`
      + 'diffuseColor.rgb = mix(diffuseColor.rgb, lo4TireLine1 * lo4LineShade, lo4LineW.x);\n'
      + 'diffuseColor.rgb = mix(diffuseColor.rgb, lo4TireLine2 * lo4LineShade, lo4LineW.y);\n'
      + 'diffuseColor.rgb = mix(diffuseColor.rgb, lo4TireLine3 * lo4LineShade, lo4LineW.z);\n'
      + '#endif\n';
    shader.fragmentShader = 'uniform vec3 lo4TireLine1;\nuniform vec3 lo4TireLine2;\nuniform vec3 lo4TireLine3;\n'
      + (separateMask ? 'uniform sampler2D lo4TireLineMask;\n' : '')
      + shader.fragmentShader.replace('#include <emissivemap_fragment>', block + '#include <emissivemap_fragment>');
  };
  material.customProgramCacheKey = () => prevKey + (separateMask ? '|lo4-tire-lines-mask-v2|' + tileV : '|lo4-tire-lines-v2|' + tileV);
  material.userData.lo4TireLinesInstalled = true;
  material.needsUpdate = true;
  return true;
}

function installWheelFlop(material, flop) {
  if (!material || !flop) return false;
  const prevCompile = material.onBeforeCompile;
  // 既定の鍵は onBeforeCompile の文字列なので、差し替える前の鍵を今求めて残す（前の置き換えの違いを鍵に残す）。
  const prevKey = typeof material.customProgramCacheKey === 'function' ? String(material.customProgramCacheKey()) : '';
  const color = flop.color.clone();
  material.onBeforeCompile = (shader, renderer) => {
    if (typeof prevCompile === 'function') prevCompile.call(material, shader, renderer);
    shader.uniforms.lo4WheelFlopColor = {value: color};
    shader.uniforms.lo4WheelFlopStrength = {value: flop.strength};
    shader.uniforms.lo4WheelFlopPower = {value: flop.power};
    shader.fragmentShader = 'uniform vec3 lo4WheelFlopColor;\nuniform float lo4WheelFlopStrength;\nuniform float lo4WheelFlopPower;\n'
      + shader.fragmentShader.replace('#include <normal_fragment_maps>',
        '#include <normal_fragment_maps>\n  { float lo4WheelNdotV = abs(dot(normalize(normal), normalize(vViewPosition)));\n'
        + '    diffuseColor.rgb = mix(diffuseColor.rgb, lo4WheelFlopColor, clamp(lo4WheelFlopStrength * pow(1.0 - lo4WheelNdotV, lo4WheelFlopPower), 0.0, 1.0)); }');
  };
  material.customProgramCacheKey = () => prevKey + '|lo4-wheel-flop-v1';
  material.userData = {...material.userData, lo4fh6_wheel_flop_color: flop.hex};
  material.needsUpdate = true;
  return true;
}

function r175AutomotiveBaselineCandidate(basePaint = assetRoutingBasePaint()) {
  const current = basePaintViewerCandidate(basePaint);
  const family = String(basePaint?.shader_family || '').toLowerCase();
  if (!['car_automotive_paint', 'car_automotive_paint_user', 'car_candy_paint', 'car_candy_paint_user', 'car_glitter_paint', 'car_glitter_paint_user'].includes(family)) {
    return current;
  }
  const params = basePaint?.game_material_parameters || {};
  const numeric = (name, fallback = null) => {
    const value = Number(params?.[name]);
    return Number.isFinite(value) ? value : fallback;
  };
  const clamp01 = value => Math.max(0.0, Math.min(1.0, value));
  const clearcoatRoughness = clamp01(numeric('clearcoat_roughness', Number(current.clearcoat_roughness) || 0.0));
  const roughnessShift = numeric('roughness_shift', null);
  const flakeRoughness = numeric('flake_roughness', null);
  const flakeCoverage = clamp01(numeric('flake_coverage', 0.0));
  let roughness = 0.30 + 0.35 * clearcoatRoughness;
  if (roughnessShift !== null && roughnessShift < 0.0) roughness += 0.25 * roughnessShift;
  if (flakeRoughness !== null && flakeCoverage > 0.0) {
    roughness = Math.min(roughness, Math.max(0.18, Math.min(0.42, flakeRoughness)));
  }
  return {
    ...current,
    roughness: clamp01(roughness),
    env_map_intensity: flakeCoverage > 0.0 ? 1.30 : 1.20,
    flake_response_strength: 0.0,
    glancing_response_strength: 0.0,
    source: 'diagnostic_r175_automotive_baseline',
  };
}


function assetRoutingBasePaintColorHex() {
  const selection = renderContract?.base_paint_selection || {};
  if (selection.color_available === false) return null;
  return renderContract?.base_paint_color_rgba_hex
    || selection.primary_color_rgba_hex
    || null;
}

function viewerMaterialLabel(mode) {
  return mode === 'physical'
    ? t('material.physical')
    : mode === 'asset_routing'
      ? t('material.asset_routing')
    : mode === 'asset_routing_r175_baseline'
      ? t('material.asset_routing_r175_baseline')
    : mode === 'carbon_detail_uv0_probe'
      ? t('material.carbon_detail_uv0_probe')
    : mode === 'carbon_detail_uv1_probe'
      ? t('material.carbon_detail_uv1_probe')
    : mode === 'carbon_detail_texture_uv0_probe'
      ? t('material.carbon_detail_texture_uv0_probe')
    : mode === 'carbon_detail_texture_uv1_probe'
      ? t('material.carbon_detail_texture_uv1_probe')
    : mode === 'carbon_mask_texture_uv0_probe'
      ? t('material.carbon_mask_texture_uv0_probe')
    : mode === 'carbon_mask_texture_uv1_probe'
      ? t('material.carbon_mask_texture_uv1_probe')
    : mode === 'asset_routing_roughness'
      ? t('material.asset_routing_roughness')
    : mode === 'asset_routing_roughness_032'
      ? t('material.asset_routing_roughness_032')
    : mode === 'asset_routing_roughness_036'
      ? t('material.asset_routing_roughness_036')
    : mode === 'asset_routing_clearcoat'
      ? t('material.asset_routing_clearcoat')
    : mode === 'asset_routing_ibl'
      ? t('material.asset_routing_ibl')
    : mode === 'base_paint_direct'
      ? t('material.base_paint_direct')
    : mode === 'base_paint_mask'
      ? t('material.base_paint_mask')
    : mode === 'reflection_only'
      ? t('material.reflection_only')
    : mode === 'reflection_boost'
      ? t('material.reflection_boost')
    : mode === 'basic'
      ? t('material.basic')
      : mode === 'decal_alpha'
        ? t('material.decal_alpha')
        : mode === 'decal_luma'
          ? t('material.decal_luma')
          : t('material.diagnostic');
}

function comparePartner(mode) {
  if (mode === 'carbon_detail_uv0_probe') return 'carbon_detail_uv1_probe';
  if (mode === 'carbon_detail_uv1_probe') return 'carbon_detail_uv0_probe';
  if (mode === 'carbon_detail_texture_uv0_probe') return 'carbon_detail_texture_uv1_probe';
  if (mode === 'carbon_detail_texture_uv1_probe') return 'carbon_detail_texture_uv0_probe';
  if (mode === 'carbon_mask_texture_uv0_probe') return 'carbon_mask_texture_uv1_probe';
  if (mode === 'carbon_mask_texture_uv1_probe') return 'carbon_mask_texture_uv0_probe';
  if (mode === 'asset_routing_r175_baseline') return 'asset_routing';
  if (['asset_routing_roughness', 'asset_routing_clearcoat', 'asset_routing_ibl'].includes(mode)) return 'asset_routing';
  if (['asset_routing_roughness_032', 'asset_routing_roughness_036'].includes(mode)) return 'asset_routing';
  if (mode === 'asset_routing') return 'physical';
  if (mode === 'physical') return 'asset_routing';
  if (mode === 'basic') return 'physical';
  return null;
}

function canCompareMaterials() {
  return materialMode === 'asset_routing'
    || materialMode === 'asset_routing_r175_baseline'
    || materialMode === 'carbon_detail_uv0_probe'
    || materialMode === 'carbon_detail_uv1_probe'
    || materialMode === 'carbon_detail_texture_uv0_probe'
    || materialMode === 'carbon_detail_texture_uv1_probe'
    || materialMode === 'carbon_mask_texture_uv0_probe'
    || materialMode === 'carbon_mask_texture_uv1_probe'
    || materialMode === 'asset_routing_roughness'
    || materialMode === 'asset_routing_roughness_032'
    || materialMode === 'asset_routing_roughness_036'
    || materialMode === 'asset_routing_clearcoat'
    || materialMode === 'asset_routing_ibl'
    || materialMode === 'physical'
    || materialMode === 'basic';
}

function effectiveCompareMode() {
  return canCompareMaterials() ? compareMode : 'off';
}

// 以前は研究の値を変えると表示プリセットを「カスタム」にしていた。画質の段（2026-11-28）は研究・診断用の値と別なので、
// 何もしない（照明などの呼び出し元を変えないため、名前は残す）。
function markDisplayPresetCustom() {}

// チェック変更時にリロードする。カメラ・面・他表示設定はURLとsessionStorageで保持。
function switchAppearanceOption(key, enabled) {
  saveViewerReloadState();
  const next = new URL(window.location.href);
  next.searchParams.set(key, enabled ? 'on' : 'off');
  viewerEvent('appearance-toggle', '', {key, enabled, defaultOn:true});
  window.location.replace(next.toString());
}

function saveViewerReloadState() {
  try {
    window.sessionStorage.setItem('lo4fh6-viewer-reload-state-v1', JSON.stringify({
      // 読み直した後の車が同じときだけ使う（2026-12-09。ペイント無しの欄から開き直すと、Python が差し替えでなく
      // ページの読み直しで開くことがある。別の車を開いたときに、前の車の視点を使わない）
      car_id: currentCarId(),
      // 運転席の視点のときは、外の初めの位置を残す（読み直した後は外の画角に戻るため）
      camera: (driverViewState ? homeCamera : camera.position).toArray(),
      target: (driverViewState ? homeTarget : controls.target).toArray(),
      section: activeSectionFilter,
      // 車体をひっくり返した状態（2026-12-07。同じページの読み直しだけで引き継ぐ）
      flipped: vehicleFlipped,
    }));
  } catch (_error) {
    // sessionStorageが利用できなくても再読込機能は維持する。
  }
}

function recoverMaterialShaderFailure(error) {
  const message = String(error?.message || error || '');
  if (!message.includes('could not compile the livery shader')) return false;
  // 既定ONはPR67/68の既存成功復旧動作を保護。OFFは例外を握りつぶさず停止。
  if (recoverableShaderContinueToggle?.checked === false) return false;
  const failedMode = materialMode;
  const fallbackMode = lastRenderableMaterialMode !== failedMode
    && variantRoots.has(lastRenderableMaterialMode)
    ? lastRenderableMaterialMode
    : 'physical';
  if (fallbackMode === failedMode || !variantRoots.has(fallbackMode)) return false;
  markDisplayPresetCustom();
  materialMode = fallbackMode;
  materialModeSelect.value = fallbackMode;
  compareMode = 'off';
  applyLightProfile(materialMode);
  replaceViewerParam('material', materialMode, 'asset_routing');
  replaceViewerParam('compare', compareMode, 'off');
  updateCompareControls();
  rebuildStudioEnvironment();
  const warning = t('error.shader_mode_fallback', {
    failed: viewerMaterialLabel(failedMode),
    fallback: viewerMaterialLabel(fallbackMode),
  });
  setStatus(warning, true);
  // Scene/phaseが次フレームへ進んでも、元Shader失敗の警告は画面から消さない。
  if (renderErrorWarning) {
    renderErrorWarning.textContent = warning;
    renderErrorWarning.classList.remove('hidden');
  }
  viewerEvent('shader-mode-fallback', message, {failedMode, fallbackMode, recoveryEnabled:true, originalShaderFailed:true});
  requestRender();
  return true;
}

function syncCompareOutputs() {
  compareModeSelect.value = compareMode;
  compareSplitInput.value = String(compareSplit);
  compareSplitOutput.value = `${Math.round(compareSplit)}%`;
  differenceGainInput.value = String(differenceGain);
  differenceGainOutput.value = `${differenceGain.toFixed(differenceGain % 1 === 0 ? 0 : 1)}×`;
}

function replaceViewerParam(name, value, defaultValue = null) {
  const url = new URL(window.location.href);
  if (defaultValue !== null && String(value) === String(defaultValue)) {
    url.searchParams.delete(name);
  } else {
    url.searchParams.set(name, String(value));
  }
  window.history.replaceState(null, '', url.toString());
}

function setVariantVisibility(primaryMode = null) {
  if (primaryMode && modelReady) ensureVariantRoot(primaryMode);
  for (const [mode, root] of variantRoots.entries()) {
    root.visible = mode === primaryMode;
  }
}

function updateCompareInfo() {
  if (!compareInfo) return;
  const partner = comparePartner(materialMode);
  const mode = effectiveCompareMode();
  const glassLabel = glassModeSelect.options[glassModeSelect.selectedIndex]?.text || t('glass.game');
  if (mode === 'off' || !partner) {
    setCompareInfoText(t('info.mode', {material: viewerMaterialLabel(materialMode), glass: glassLabel}));
    return;
  }
  if (mode === 'split') {
    setCompareInfoText(t('info.compare_split', {
      left: viewerMaterialLabel(materialMode),
      right: viewerMaterialLabel(partner),
      split: Math.round(compareSplit),
    }));
    return;
  }
  if (mode === 'difference') {
    setCompareInfoText(t('info.compare_difference', {
      left: viewerMaterialLabel(materialMode),
      right: viewerMaterialLabel(partner),
      gain: differenceGain.toFixed(differenceGain % 1 === 0 ? 0 : 1),
    }));
    return;
  }
  if (mode === 'heatmap') {
    setCompareInfoText(t('info.compare_heatmap', {
      left: viewerMaterialLabel(materialMode),
      right: viewerMaterialLabel(partner),
      gain: differenceGain.toFixed(differenceGain % 1 === 0 ? 0 : 1),
    }));
    return;
  }
  setCompareInfoText(t('info.compare_flicker', {
    left: viewerMaterialLabel(materialMode),
    right: viewerMaterialLabel(partner),
  }));
}

function updateCompareControls() {
  const enabled = canCompareMaterials();
  if (!enabled) compareMode = 'off';
  compareModeSelect.disabled = !enabled;
  syncCompareOutputs();
  const splitVisible = enabled && compareMode === 'split';
  const gainVisible = enabled && ['difference', 'heatmap'].includes(compareMode);
  compareSplitControl.classList.toggle('hidden', !splitVisible);
  differenceGainControl.classList.toggle('hidden', !gainVisible);
  reflectionAngleControl.classList.toggle('hidden', !['sweep', 'reference'].includes(environmentMode));
  reflectionStrengthControl.classList.toggle('hidden', !(isAssetRoutingMode(materialMode) || ['reflection_only', 'reflection_boost', 'physical', 'basic'].includes(materialMode)));
  updateCompareInfo();
}

function disposeCompareTargets() {
  if (compareRenderTargetA) trackedTextures.delete(compareRenderTargetA.texture);
  if (compareRenderTargetB) trackedTextures.delete(compareRenderTargetB.texture);
  compareRenderTargetA?.dispose();
  compareRenderTargetB?.dispose();
  compareRenderTargetA = null;
  compareRenderTargetB = null;
}

function presentationAAProfile() {
  const qualityDefaults = renderQuality === 'reference'
    ? {soft: 0.72, standard: 1.0, strong: 1.0, veryStrong: 1.0}
    : renderQuality === 'high'
      ? {soft: 0.58, standard: 0.78, strong: 0.96, veryStrong: 1.0}
      : {soft: 0.46, standard: 0.64, strong: 0.82, veryStrong: 0.94};
  if (aaMode === 'soft') {
    return {
      edgeStrength: qualityDefaults.soft,
      contrastThreshold: 0.0200,
      supersampleScale: renderQuality === 'reference' ? 1.10 : 1.0,
      searchSpan: 7.0,
      subpixelBlend: 0.04,
      label: 'soft',
    };
  }
  if (aaMode === 'strong') {
    return {
      edgeStrength: qualityDefaults.strong,
      contrastThreshold: 0.0100,
      supersampleScale: renderQuality === 'reference' ? 1.55 : 1.22,
      searchSpan: 11.0,
      subpixelBlend: 0.14,
      label: 'strong',
    };
  }
  if (aaMode === 'very_strong') {
    return {
      edgeStrength: qualityDefaults.veryStrong,
      contrastThreshold: 0.0078,
      supersampleScale: renderQuality === 'reference' ? 1.85 : 1.34,
      searchSpan: 14.0,
      subpixelBlend: 0.24,
      label: 'very_strong',
    };
  }
  return {
    edgeStrength: qualityDefaults.standard,
    contrastThreshold: 0.0156,
    supersampleScale: renderQuality === 'reference' ? 1.25 : 1.0,
    searchSpan: 8.0,
    subpixelBlend: 0.08,
    label: 'standard',
  };
}

function shouldUsePresentationAA() {
  return presentationAAEnabled && aaMode !== 'off';
}

function presentationSupersampleScale() {
  return presentationAAProfile().supersampleScale;
}

function disposePresentationTargets() {
  if (presentationRenderTarget) trackedTextures.delete(presentationRenderTarget.texture);
  presentationRenderTarget?.dispose();
  presentationRenderTarget = null;
}

function ensurePresentationComposite() {
  if (presentationCompositeScene && presentationCompositeCamera && presentationCompositeMaterial) return;
  presentationCompositeScene = new THREE.Scene();
  presentationCompositeCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  presentationCompositeMaterial = trackMaterial(new THREE.ShaderMaterial({
    uniforms: {
      tDiffuse: { value: null },
      inverseResolution: { value: new THREE.Vector2(1, 1) },
      edgeStrength: { value: 0.75 },
      contrastThreshold: { value: 0.0156 },
      searchSpan: { value: 8.0 },
      subpixelBlend: { value: 0.08 },
      lo4Exposure: { value: renderer.toneMappingExposure },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy, 0.0, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D tDiffuse;
      uniform vec2 inverseResolution;
      uniform float edgeStrength;
      uniform float contrastThreshold;
      uniform float searchSpan;
      uniform float subpixelBlend;
      uniform float lo4Exposure;
      varying vec2 vUv;

      vec3 lo4RRTAndODTFit(vec3 value) {
        vec3 a = value * (value + 0.0245786) - 0.000090537;
        vec3 b = value * (0.983729 * value + 0.4329510) + 0.238081;
        return a / b;
      }

      // 露出が負なら、ACES の後に「HDR の見え方に寄せる」の表示の色域（材質の側の CustomToneMapping と同じ式）
      ${LO4_XBOX_DISPLAY_GAMUT_GLSL}
      vec3 lo4ACESFilmicCore(vec3 color, float exposure) {
        const mat3 inputMat = mat3(
          vec3(0.59719, 0.07600, 0.02840),
          vec3(0.35458, 0.90834, 0.13383),
          vec3(0.04823, 0.01566, 0.83777)
        );
        const mat3 outputMat = mat3(
          vec3(1.60475, -0.10208, -0.00327),
          vec3(-0.53108, 1.10813, -0.07276),
          vec3(-0.07367, -0.00605, 1.07602)
        );
        color *= exposure / 0.6;
        color = inputMat * color;
        color = lo4RRTAndODTFit(color);
        color = outputMat * color;
        return clamp(color, 0.0, 1.0);
      }

      vec3 lo4ACESFilmic(vec3 color) {
        if (lo4Exposure < 0.0) return lo4XboxDisplayGamut(lo4ACESFilmicCore(color, -lo4Exposure));
        return lo4ACESFilmicCore(color, lo4Exposure);
      }

      vec3 lo4SrgbOETF(vec3 color) {
        vec3 lo = color * 12.92;
        vec3 hi = pow(max(color, vec3(0.0)), vec3(0.41666)) * 1.055 - vec3(0.055);
        return mix(hi, lo, vec3(lessThanEqual(color, vec3(0.0031308))));
      }

      vec3 lo4SampleToneMapped(vec2 uv) {
        return lo4ACESFilmic(texture2D(tDiffuse, uv).rgb);
      }

      // LO4FH6の研究用エッジ補完（r84）。
      // 独自の小型3×3勾配・被覆率フィルターで、FXAA/SMAAから移植していない。
      // 後処理AAは任意で既定OFFとし、面全体の合成AAを比較基準とする。
      float lo4EdgeLuma(vec3 rgb) {
        return dot(rgb, vec3(0.299, 0.587, 0.114));
      }

      void main() {
        vec2 texel = inverseResolution;
        vec3 rgbM = lo4SampleToneMapped(vUv);
        vec3 rgbNW = lo4SampleToneMapped(vUv + vec2(-texel.x, -texel.y));
        vec3 rgbNE = lo4SampleToneMapped(vUv + vec2( texel.x, -texel.y));
        vec3 rgbSW = lo4SampleToneMapped(vUv + vec2(-texel.x,  texel.y));
        vec3 rgbSE = lo4SampleToneMapped(vUv + vec2( texel.x,  texel.y));
        vec3 rgbN = lo4SampleToneMapped(vUv + vec2(0.0, -texel.y));
        vec3 rgbS = lo4SampleToneMapped(vUv + vec2(0.0,  texel.y));
        vec3 rgbW = lo4SampleToneMapped(vUv + vec2(-texel.x, 0.0));
        vec3 rgbE = lo4SampleToneMapped(vUv + vec2( texel.x, 0.0));

        float lumaM = lo4EdgeLuma(rgbM);
        float lumaNW = lo4EdgeLuma(rgbNW);
        float lumaNE = lo4EdgeLuma(rgbNE);
        float lumaSW = lo4EdgeLuma(rgbSW);
        float lumaSE = lo4EdgeLuma(rgbSE);
        float lumaN = lo4EdgeLuma(rgbN);
        float lumaS = lo4EdgeLuma(rgbS);
        float lumaW = lo4EdgeLuma(rgbW);
        float lumaE = lo4EdgeLuma(rgbE);

        float lumaMin = min(lumaM, min(min(min(lumaN, lumaS), min(lumaW, lumaE)), min(min(lumaNW, lumaNE), min(lumaSW, lumaSE))));
        float lumaMax = max(lumaM, max(max(max(lumaN, lumaS), max(lumaW, lumaE)), max(max(lumaNW, lumaNE), max(lumaSW, lumaSE))));
        float contrast = lumaMax - lumaMin;
        vec3 finalColor = rgbM;

        if (contrast >= contrastThreshold) {
          // Sobel型の局所輝度勾配。正規化した勾配をエッジ法線として使用し、
          // 両側をサンプリングしてサブピクセル被覆率を推定する。
          // 外部AA Shaderへの依存はない。
          float gx = (lumaNE + 2.0 * lumaE + lumaSE) - (lumaNW + 2.0 * lumaW + lumaSW);
          float gy = (lumaSW + 2.0 * lumaS + lumaSE) - (lumaNW + 2.0 * lumaN + lumaNE);
          vec2 gradient = vec2(gx, gy);
          float gradientLength = max(length(gradient), 1.0e-6);
          vec2 normal = gradient / gradientLength;
          float radius = clamp(searchSpan * 0.0625, 0.35, 0.90);
          vec2 offset = normal * texel * radius;
          vec3 sideA = lo4SampleToneMapped(vUv - offset);
          vec3 sideB = lo4SampleToneMapped(vUv + offset);
          vec3 coverageEstimate = (rgbM * 2.0 + sideA + sideB) * 0.25;
          vec3 neighborhoodAvg = (rgbM * 2.0 + rgbN + rgbS + rgbW + rgbE + rgbNW + rgbNE + rgbSW + rgbSE) / 10.0;
          float edgeBlend = smoothstep(contrastThreshold, contrastThreshold * 4.0, contrast);
          vec3 edgeResolved = mix(rgbM, coverageEstimate, edgeStrength * edgeBlend);
          finalColor = mix(edgeResolved, neighborhoodAvg, subpixelBlend * edgeBlend);
        }

        gl_FragColor = vec4(lo4SrgbOETF(finalColor), 1.0);
      }
    `,
    depthTest: false,
    depthWrite: false,
    toneMapped: false,
  }));
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), presentationCompositeMaterial);
  trackedGeometries.add(quad.geometry);
  presentationCompositeScene.add(quad);
}

function ensurePresentationTarget() {
  if (!shouldUsePresentationAA()) return;
  ensurePresentationComposite();
  const size = renderer.getDrawingBufferSize(new THREE.Vector2());
  const scale = presentationSupersampleScale();
  const maximum = Math.max(1, renderer.capabilities.maxTextureSize || 4096);
  let width = Math.max(1, Math.round(size.x * scale));
  let height = Math.max(1, Math.round(size.y * scale));
  const cap = Math.min(1, maximum / width, maximum / height);
  width = Math.max(1, Math.round(width * cap));
  height = Math.max(1, Math.round(height * cap));
  const needsNewTarget = !presentationRenderTarget || presentationRenderTarget.width !== width || presentationRenderTarget.height !== height;
  if (needsNewTarget) {
    disposePresentationTargets();
    presentationRenderTarget = new THREE.WebGLRenderTarget(width, height, { depthBuffer: true });
    presentationRenderTarget.texture.colorSpace = THREE.NoColorSpace;
    const maximumSamples = gl.MAX_SAMPLES ? Number(gl.getParameter(gl.MAX_SAMPLES) || 0) : 0;
    presentationRenderTarget.samples = Math.min(4, Math.max(0, maximumSamples));
    trackTexture(presentationRenderTarget.texture);
  }
  const aaProfile = presentationAAProfile();
  presentationCompositeMaterial.uniforms.inverseResolution.value.set(1 / width, 1 / height);
  presentationCompositeMaterial.uniforms.edgeStrength.value = aaProfile.edgeStrength;
  presentationCompositeMaterial.uniforms.contrastThreshold.value = aaProfile.contrastThreshold;
  presentationCompositeMaterial.uniforms.searchSpan.value = aaProfile.searchSpan;
  presentationCompositeMaterial.uniforms.subpixelBlend.value = aaProfile.subpixelBlend;
  presentationCompositeMaterial.uniforms.lo4Exposure.value = renderer.toneMappingExposure;
}

function presentRenderTarget(target, outputTarget = null) {
  if (!target) return;
  resetTargetOrDefault(outputTarget);
  presentationCompositeMaterial.uniforms.tDiffuse.value = target.texture;
  renderer.render(presentationCompositeScene, presentationCompositeCamera);
}

function ensureCompareComposite() {
  if (compareCompositeScene && compareCompositeCamera && compareCompositeMaterial) return;
  compareCompositeScene = new THREE.Scene();
  compareCompositeCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  compareCompositeMaterial = trackMaterial(new THREE.ShaderMaterial({
    uniforms: {
      sceneA: { value: null },
      sceneB: { value: null },
      gain: { value: differenceGain },
      split: { value: compareSplit / 100 },
      mode: { value: 1 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = vec4(position.xy, 0.0, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D sceneA;
      uniform sampler2D sceneB;
      uniform float gain;
      uniform float split;
      uniform float mode;
      varying vec2 vUv;
      void main() {
        vec4 a = texture2D(sceneA, vUv);
        vec4 b = texture2D(sceneB, vUv);
        if (mode < 1.5) {
          gl_FragColor = vUv.x <= split ? a : b;
          return;
        }
        vec3 diff = clamp(abs(a.rgb - b.rgb) * gain, 0.0, 1.0);
        vec3 reference = 0.5 * (a.rgb + b.rgb);
        float referenceLuma = dot(reference, vec3(0.2126, 0.7152, 0.0722));
        if (mode < 2.5) {
          // r178：2つの材質応答が近い場合、純粋な差分画像はほぼ黒になる。
          // RGB実測差分は変更せず、薄い無彩色の参照画像を重ねて
          // 車体輪郭と差異の位置を判別可能にする。
          // この背景画像は診断専用で、差分量には算入しない。
          vec3 context = vec3(referenceLuma * 0.08);
          gl_FragColor = vec4(clamp(context + diff, 0.0, 1.0), 1.0);
          return;
        }
        // r179：上記の生差分を保持し、微小な材質応答差には別の知覚用Heatmapを用意する。
        // 平方根での強調は可視化専用で、RGB実測差分の置換や再入力はしない。
        // 差分が小さい箇所は青／シアン、中程度は黄、最大は赤に近付ける。
        float diffMagnitude = max(diff.r, max(diff.g, diff.b));
        float heatStrength = sqrt(clamp(diffMagnitude, 0.0, 1.0));
        vec3 heatBlue = vec3(0.08, 0.24, 1.00);
        vec3 heatCyan = vec3(0.00, 0.95, 1.00);
        vec3 heatYellow = vec3(1.00, 0.90, 0.05);
        vec3 heatRed = vec3(1.00, 0.08, 0.02);
        vec3 heatColor = heatStrength < 0.33
          ? mix(heatBlue, heatCyan, heatStrength / 0.33)
          : (heatStrength < 0.66
            ? mix(heatCyan, heatYellow, (heatStrength - 0.33) / 0.33)
            : mix(heatYellow, heatRed, (heatStrength - 0.66) / 0.34));
        vec3 heat = heatColor * heatStrength;
        vec3 heatContext = vec3(referenceLuma * 0.05);
        gl_FragColor = vec4(clamp(heatContext + heat, 0.0, 1.0), 1.0);
      }
    `,
    depthTest: false,
    depthWrite: false,
  }));
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), compareCompositeMaterial);
  trackedGeometries.add(quad.geometry);
  compareCompositeScene.add(quad);
}

function ensureCompareTargets() {
  ensureCompareComposite();
  const size = renderer.getDrawingBufferSize(new THREE.Vector2());
  const width = Math.max(1, Math.round(size.x));
  const height = Math.max(1, Math.round(size.y));
  const needsNewTarget = target => !target || target.width !== width || target.height !== height;
  if (needsNewTarget(compareRenderTargetA) || needsNewTarget(compareRenderTargetB)) {
    disposeCompareTargets();
    compareRenderTargetA = new THREE.WebGLRenderTarget(width, height, { depthBuffer: true });
    compareRenderTargetB = new THREE.WebGLRenderTarget(width, height, { depthBuffer: true });
    trackTexture(compareRenderTargetA.texture);
    trackTexture(compareRenderTargetB.texture);
  }
  compareCompositeMaterial.uniforms.gain.value = differenceGain;
  compareCompositeMaterial.uniforms.split.value = compareSplit / 100;
}

function resetDefaultRendererState() {
  renderer.setRenderTarget(null);
  const size = renderer.getSize(new THREE.Vector2());
  const width = Math.max(1, Math.round(size.x));
  const height = Math.max(1, Math.round(size.y));
  renderer.setScissorTest(false);
  renderer.setScissor(0, 0, width, height);
  renderer.setViewport(0, 0, width, height);
  renderer.clear(true, true, true);
}

function resetRenderTargetState(target) {
  // WebGLRenderer.setRenderTarget()は対象固有の画素座標Viewport／Scissorを復元する。
  // renderer.setViewport()は論理描画器座標で指定され、オフスクリーン経路に
  // DPRを再適用する恐れがあるため、ここでは呼び出さない。
  target.viewport.set(0, 0, target.width, target.height);
  target.scissor.set(0, 0, target.width, target.height);
  target.scissorTest = false;
  renderer.setRenderTarget(target);
  renderer.clear(true, true, true);
}

function resetTargetOrDefault(target) {
  if (target) resetRenderTargetState(target);
  else resetDefaultRendererState();
}

// 読み込み・差し替えの最初の 1 枚の前に、物を作らずに照明の状態だけを用意する（2026-11-20）。three.js は 1 枚ごとに、
// 影を照明の準備より先に描くので、起動後の最初の 1 枚の影の深さのシェーダーは「影 0 個」の鍵で作られ、最初の差し替えで
// 「影 1 個」の鍵で作り直していた（シェーダーの文は同じで、鍵だけが違う）。空の場面を、本当の場面を対象にして compile
// すると、本当の場面の光と影を数えて照明の状態だけを用意する（材質は作らず、描く物・影の結果は変わらない）。
const shadowLightPrimingScene = new THREE.Scene();

// カメラの近い面を、車と床までの近い方の距離の半分以下で選ぶ（2026-12-25）。0.01 m に固定していたので、離れるほど奥行きの
// 精度が落ち（11 m で約 0.7 mm）、ホイールの模様とその下の金属のように重なった面の前後が入れ替わって、模様が黒く欠けた。
// 段にして、視点を少し動かすたびに投影が変わらないようにする。運転席の視点は専用の値（DRIVER_VIEW_NEAR）のまま
const CAMERA_NEAR_STEPS = Object.freeze([0.2, 0.1, 0.05, 0.02]);
const CAMERA_NEAR_MIN = 0.01;
function updateCameraNear() {
  if (driverViewState || !modelBounds) return;
  const room = 0.5 * Math.min(displayedVehicleBounds(modelBounds).distanceToPoint(camera.position),
    Math.abs(camera.position.y - floor.position.y));
  const near = CAMERA_NEAR_STEPS.find(step => step <= room) || CAMERA_NEAR_MIN;
  if (camera.near === near) return;
  camera.near = near;
  camera.updateProjectionMatrix();
}

function renderSceneVariant(variantMode, target = null) {
  updateCameraNear();
  const firstPass = modelReady && !firstFrameReady;
  const begin = firstPass ? performance.now() : 0;
  setVariantVisibility(variantMode);
  if (target) resetRenderTargetState(target);
  else resetDefaultRendererState();
  if (firstPass) renderer.compile(shadowLightPrimingScene, camera, scene);
  const beforeRender = firstPass ? performance.now() : 0;
  renderer.render(scene, camera);
  // 実描画命令に乗った原本Wheel材質数を一度だけ表示。Xbox見た目の承認とは区別。
  if (wheelSource === 'source-verified' && sourceNeutralResearch) {
    const audit = sourceWheelMaterialAudit.variants.get(variantMode);
    if (audit && !audit.reported) {
      audit.reported = true;
      const claims = sourceWheelMaterialAudit.declared || {signedMaterials:0,signedWheelPrimitives:0};
      const result = {glb:sourceWheelMaterialAudit.glb, retained:audit.retained,
        submitted:audit.drawn.size, variant:variantMode,
        signedMaterials:claims.signedMaterials, signedWheelPrimitives:claims.signedWheelPrimitives,
        gltfMaterialRecognitionMismatch:claims.signedWheelPrimitives > 0 && sourceWheelMaterialAudit.glb === 0,
        unresolvedPaintOutputColor:audit.unresolvedPaintOutputColor || 0,
        provenPaintInputRoutes:audit.provenPaintInputRoutes || 0,
        unresolvedPaintInputRoutes:audit.unresolvedPaintInputRoutes || 0,
        sourcePrimaryResearchApplied:audit.researchApplied || 0,
        sourcePrimaryResearchRejected:audit.researchRejected || {},
        sourceOnly:true, pixelParityApproved:false};
      window.__lo4fh6SourceWheelMaterialDrawAudit = result;
      viewerEvent('source-wheel-material-gpu-submission', '', result);
      if (sourceWheelStandardAutoEnabled) {
        const standardAudit = summarizeWheelPaintStandardDraw({
          variant:variantMode,
          declared:result.glb,retained:result.retained,drawSubmitted:audit.drawn,
          wheelPaintUnresolved:result.unresolvedPaintOutputColor,
          primarySourceRoutes:result.provenPaintInputRoutes,
          unresolvedSourceRoutes:result.unresolvedPaintInputRoutes,
          researchAppliedUuids:audit.researchAppliedUuids,
          lipFallbackUuids:audit.lipFallbackUuids,
          rejected:result.sourcePrimaryResearchRejected,
        });
        window.__lo4fh6WheelPaintStandardDrawAudit = standardAudit;
        viewerEvent('source-wheel-paint-standard-signed-draw', '', standardAudit);
      }
      if (assemblyInfo && !sourceWheelMaterialAudit.delivered) {
        assemblyInfo.textContent += '\n' + t('info.wheel_source_images', {
          glb: result.glb, retained: result.retained, submitted: result.submitted});
        assemblyInfo.textContent += '\n' + t('info.wheel_glb_materials', {
          materials: result.signedMaterials, primitives: result.signedWheelPrimitives});
        if (result.unresolvedPaintOutputColor > 0) {
          assemblyInfo.textContent += '\n' + t('info.wheel_paint_unresolved', {count: result.unresolvedPaintOutputColor});
          assemblyInfo.textContent += '\n' + t('info.wheel_paint_routes', {
            proven: result.provenPaintInputRoutes, unresolved: result.unresolvedPaintInputRoutes});
          if (sourceWheelStandardAutoEnabled) {
            assemblyInfo.textContent += '\n' + t('info.wheel_standard_finish', {
              applied: result.sourcePrimaryResearchApplied,
              rejected: JSON.stringify(result.sourcePrimaryResearchRejected)});
          } else {
            assemblyInfo.textContent += t('info.wheel_source_only');
          }
        }
        if (result.signedWheelPrimitives === 0) {
          assemblyInfo.textContent += '\n' + t('info.wheel_unsigned');
        }
        if (result.gltfMaterialRecognitionMismatch) {
          assemblyInfo.textContent += '\n' + t('info.wheel_material_mismatch');
        }
        assemblyInfo.classList.remove('hidden');
        sourceWheelMaterialAudit.delivered = true;
      }
    }
  }
  if (firstPass) {
    timings.firstFrameVariantSetupMs = Math.round((timings.firstFrameVariantSetupMs || 0) + beforeRender - begin);
    timings.firstFrameThreeRenderMs = Math.round((timings.firstFrameThreeRenderMs || 0) + performance.now() - beforeRender);
  }
}

function renderSplitComparison(primaryMode, secondaryMode, target = null) {
  const size = target
    ? new THREE.Vector2(target.width, target.height)
    : renderer.getSize(new THREE.Vector2());
  const width = Math.max(1, Math.round(size.x));
  const height = Math.max(1, Math.round(size.y));
  const splitX = Math.max(1, Math.min(width - 1, Math.round(width * (compareSplit / 100))));

  renderSceneVariant(primaryMode, target);
  renderer.clearDepth();
  setVariantVisibility(secondaryMode);
  renderer.setScissorTest(true);
  renderer.setScissor(splitX, 0, width - splitX, height);
  renderer.setViewport(0, 0, width, height);
  renderer.render(scene, camera);
  renderer.setScissorTest(false);
  renderer.setScissor(0, 0, width, height);
  renderer.setViewport(0, 0, width, height);
}

function renderDifferenceComparison(primaryMode, secondaryMode, target = null, heatmap = false) {
  ensureCompareTargets();
  renderSceneVariant(primaryMode, compareRenderTargetA);
  renderSceneVariant(secondaryMode, compareRenderTargetB);
  setVariantVisibility(null);
  resetTargetOrDefault(target);
  compareCompositeMaterial.uniforms.sceneA.value = compareRenderTargetA.texture;
  compareCompositeMaterial.uniforms.sceneB.value = compareRenderTargetB.texture;
  compareCompositeMaterial.uniforms.mode.value = heatmap ? 3 : 2;
  renderer.render(compareCompositeScene, compareCompositeCamera);
}

function renderSelectedModeCore(timestamp, target = null) {
  carLampGlows.visible = carLampGlowsShown();  // 灯の光の輪（2026-12-09）。ライトの入・切・照明の色で決める
  // リトラクタブルのライトを開け閉めしたら、無色のレンズの光り（開き具合を掛ける）を掛け直す（2026-12-10）
  const headOpen = headLampOpenFactor();
  if (headOpen !== lastHeadLampOpenFactor) {
    lastHeadLampOpenFactor = headOpen;
    applyLampLights(lampLightsOn);
  }
  const mode = effectiveCompareMode();
  const partner = comparePartner(materialMode);
  if (mode === 'split' && partner) {
    renderSplitComparison(materialMode, partner, target);
    return;
  }
  if (mode === 'difference' && partner) {
    renderDifferenceComparison(materialMode, partner, target, false);
    return;
  }
  if (mode === 'heatmap' && partner) {
    renderDifferenceComparison(materialMode, partner, target, true);
    return;
  }
  if (mode === 'flicker' && partner) {
    const phase = Math.floor(timestamp / 700) % 2;
    renderSceneVariant(phase === 0 ? materialMode : partner, target);
    return;
  }
  renderSceneVariant(materialMode, target);
}

function renderSelectedMode(timestamp, outputTarget = null) {
  const firstPass = modelReady && !firstFrameReady;
  if (shouldUsePresentationAA()) {
    try {
      const targetStart = firstPass ? performance.now() : 0;
      ensurePresentationTarget();
      if (firstPass) timings.firstFrameAaTargetMs = Math.round(performance.now() - targetStart);
      renderSelectedModeCore(timestamp, presentationRenderTarget);
      setVariantVisibility(null);
      const compositeStart = firstPass ? performance.now() : 0;
      presentRenderTarget(presentationRenderTarget, outputTarget);
      if (firstPass) timings.firstFrameAaCompositeMs = Math.round(performance.now() - compositeStart);
      return true;
    } catch (error) {
      presentationAAEnabled = false;
      presentationAAFallbackReason = String(error?.message || error);
      disposePresentationTargets();
      presentationCompositeScene = null;
      presentationCompositeCamera = null;
      presentationCompositeMaterial = null;
      console.warn('Presentation edge resolve disabled after shader/render failure.', error);
      viewerEvent('presentation-aa-fallback', presentationAAFallbackReason);
      updateRenderInfo();
    }
  }
  renderSelectedModeCore(timestamp, outputTarget);
  return false;
}

let demoVehicleMosaic = null;
function renderDemoProtected(timestamp) {
  if (!demoVehicleMosaic) {
    demoVehicleMosaic = createDemoVehicleMosaic(THREE,renderer,scene,camera,{
      floor, contactShadowCatcher, setVariantVisibility,
      displayGamutStrength: LO4_XBOX_DISPLAY_GAMUT_STRENGTH,
      hasVehicle: () => modelReady && variantRoots.size > 0,
    });
  }
  demoVehicleMosaic.render(timestamp, materialMode, demoMosaicStrength.value,
    (time,target) => renderSelectedMode(time,target), shouldUsePresentationAA());
  viewport.classList.remove('demo-vehicle-pending','demo-vehicle-failed');
}
function meshIdentity(mesh) {
  return `${mesh.name || ''} ${mesh.material?.name || ''}`.toLowerCase();
}
// メッシュ自身の名前と材質名（ノードの名前は「入れ物の ModelBin__メッシュ」。2026-12-08）。入れ物の名前の語で、中の
// 別の部品まで決めないために使う（2616 Lamborghini Centenario のドアの外の面 doorLF_a_LODS0 は doorBadgeLF_a.modelbin の
// 中にあり、入れ物の名前の badge で「塗装でない部品」と見なされ、ドアの塗装と模様が描かれなかった）。
function meshOwnIdentity(mesh) {
  const name = String(mesh?.name || '');
  const own = name.includes('__') ? name.slice(name.indexOf('__') + 2) : name;
  return `${own} ${mesh?.material?.name || ''}`.toLowerCase();
}
function normalizedSourceEntry(value) {
  return String(value || '').replace(/\\/g, '/').replace(/^\/+/, '').toLowerCase();
}

// ボディキットが外した標準の部品（場面の根 → [親, 部品] の並び）。その場でキットを替えるとき（changeBodyKit）に戻す
// （2026-12-08）。userData に入れると、場面の複製（clone）で JSON にされるので別に持つ。
const bodyKitRemovedMeshes = new WeakMap();

function removeBodyKitReplacedMeshes(root, removedEntries) {
  const removed = new Set((Array.isArray(removedEntries) ? removedEntries : []).map(normalizedSourceEntry));
  if (!removed.size || !root) return 0;
  const targets = [];
  root.traverse(child => {
    if (!child.isMesh) return;
    const sourceEntry = normalizedSourceEntry(child.userData?.lo4_source_entry);
    if (sourceEntry && removed.has(sourceEntry)) targets.push(child);
  });
  const remembered = bodyKitRemovedMeshes.get(root) || [];
  for (const child of targets) {
    if (child.parent) remembered.push([child.parent, child]);
    child.parent?.remove(child);
  }
  bodyKitRemovedMeshes.set(root, remembered);
  return targets.length;
}

// 前のボディキットが外した標準の部品を、元の親へ戻す（戻した数）
function restoreBodyKitReplacedMeshes(root) {
  const remembered = bodyKitRemovedMeshes.get(root) || [];
  bodyKitRemovedMeshes.delete(root);
  for (const [parent, child] of remembered) parent.add(child);
  return remembered.length;
}


function isExplicitNonPaintIdentity(identity) {
  return [
    'headlight', 'headlamp', 'foglight', 'fog_lamp', 'lamp_lens',
    'taillight', 'tail_lamp', 'brakelight', 'brake_lamp', 'stoplamp',
    'indicator', 'turnsignal', 'turn_signal', 'signal_lamp', 'blinker',
    'chrome', 'badge', 'emblem', 'muffler', 'exhaust',
    'grille', 'grill', 'mesh', 'vent',
    'interior', 'seat', 'dashboard', 'dash', 'steering', 'cabin',
    'rubber', 'molding', 'wiper', 'undercarriage', 'tire',
    'blackglass', 'gls_clear'
  ].some(token => identity.includes(token));
}

// 原本の材質名が、明らかに塗装でない物（樹脂・ゴム・めっき・革・ガラス・金属・艶消しの黒）を表す部品。
// 名前が車体の部品でも、役割の補完で塗装に上げない（ドアの取っ手・窓のゴム・めっきの飾り・トランクの内側などが
// 車体の色で塗られていた。2026-11-22 の調べでは 689 車種のうち 687 車種に当たる）。
function isExplicitNonPaintMaterialName(mesh) {
  return /plastic|rubber|chrome|leather|glass|gls_|steel|alumin|zeroblack/.test(meshMaterialNameLower(mesh).split('|')[0]);
}

// 塗装（ペイント）を載せるシェーダー：車体・ホイールの塗装（car_automotive_paint…）、利用者が色を選ぶ材質（…_user）、
// 純正の模様（car_livery）。car_livery_transmissive は液体のタンク・計器のガラスの材質で、塗装ではない。
const PAINT_CAPABLE_SHADER_FAMILY = /^car_automotive_paint|_user$|^car_livery$/;

// 原本の材質（MatI→親 MaterialBin→ShaderBin。部品の色の記録 body_trim_colors の shader_family）が、塗装を載せない
// シェーダー（car_standard・car_blackhole・car_carbonfiber・car_label 等）の部品。名前が車体の部品でも、役割の補完で
// 塗装に上げない（2026-11-23。Car 2872 の前のグリルの網 bumperFHoneycomb は原本 PaintedMetal の黒、Car 3359 の
// グリルの網は材質名 titanium_tarnished で原本は Plastic の黒なのに、名前の bumper でペイントの色に塗られていた）。
// 材質名は原本の中身と合わないことがある（titanium_tarnished→Plastic）ので、原本のシェーダーで決める。
// 記録の無い部品（解析の失敗・記録の無い重ね合わせ）は今までどおり名前で決める（段階の表示の第 1 段は
// roleRecoveryBlockReason を見る）。
// 塗る場所に結び付いた部品（lo4fh6_material_binding_hash が 0 でない。Body_TertiaryColor の PaintedMetal、
// Body_SecondaryColor のカーボン等）は、ゲームでは塗る場所の記録で塗られるので、ここでは止めない。
// ただし、その塗る場所のペイントの記録の色が無効（既定のまま）なら、ゲームでは部品の原本の材質のままなので止める
// （2026-11-27。Car 4277 のボンネットのカーボンは Hood に結び付き、記録は色が無効。サムネイルはカーボンのまま）。
// 記録の仕上げがカーボン（CarbonFiberPolished 等）で、部品の原本の材質もカーボン（織り目の記録がある）なら、
// 塗装に上げずに部品のカーボンの織り目で描き、ステッカーを上に重ねる（2026-11-27。Car 4277 の前バンパーは
// Body_SecondaryColor の CarbonFiberPolished。記録の表示の色は織り目の 2 色の平均 #191919 で、黒い塗装に見えていた。
// ゲームでは織り目が見える）。
function isOriginalNonPaintShaderMaterial(mesh) {
  if (hasPaintGroupBinding(mesh)) {
    const record = paintGroupRecordForMesh(mesh);
    if (record?.state !== 'default' && !carbonFinishOnCarbonPart(mesh, record)) return false;
  }
  return hasOriginalNonPaintShader(mesh);
}

function carbonFinishOnCarbonPart(mesh, record) {
  if (record?.state !== 'custom' || !/carbonfiber/i.test(String(record.finish?.finish_material_name || ''))) return false;
  const proof = renderContract?.body_trim_colors;
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || mesh?.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  return Boolean(proof?.groups?.[sha]?.carbon_weave);
}

// 原本の材質のシェーダーが塗装を載せない物か（部品の色の記録が無ければ偽）。
function hasOriginalNonPaintShader(mesh) {
  const proof = renderContract?.body_trim_colors;
  if (proof?.schema !== 'lo4fh6.body-trim-original-color.v1' || !proof.groups) return false;
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || mesh?.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  if (!/^[0-9a-f]{64}$/.test(sha)) return false;
  const family = String(proof.groups[sha]?.shader_family || '').toLowerCase();
  return Boolean(family) && !PAINT_CAPABLE_SHADER_FAMILY.test(family);
}

// 原本の材質のまま描く部品のうち、ペイントのステッカーを上に重ねる部品（2026-11-27）。
// 原本の材質がステッカーを重ねる印（MaskedLiveryBool。データの側の masked_livery。原本の既定で真なのは
// car_carbonfiber だけ）を持ち、ペイントの UV（TEXCOORD_3）がある車体の部品で、役割の補完を原本のシェーダーで
// 止めた物。ゲームでは下地はカーボンのまま、その上に利用者のステッカーが描かれる（Car 4277 のボンネット・
// 前バンパー・トランクのカーボン。以前はステッカーが描かれなかった）。
// 塗る場所に結び付いていない部品（結び付けの値が 0）には重ねない（Car 4231 のカナード・スプリッターは結び付けが無く、
// 重ねるとペイントの地の色で白く覆われた。ゲームでは暗いカーボンのまま）。
//
// 2026-12-08：名前の判定（樹脂・めっき等の材質名、入れ物・部品の名前の vent 等）で役割の補完に入らなかった外装の部品も、
// 原本の材質のシェーダーの印でゲームが模様を描く物なら重ねる（模様が消える不具合を無くす）。印は、カーボン
// （car_carbonfiber）は MaskedLiveryBool（記録の masked_livery）、塗装（car_automotive_paint 等）は UserLiverySwitchBool
// （記録の user_livery。部品の色の記録の版 r15）。手持ちのペイントのある全車種の調べで、Car 3311・4264（FXX K）のドア・
// ボンネット、3860・4160 のバンパー、2616・2910 のカーボンの通気口など 19 メッシュが当たった（材質名は plastic 等でも、
// シェーダーは塗装で印が真）。印が偽・印の無いシェーダー（car_standard 等）の部品には重ねない。
function maskedLiveryOverlayMesh(mesh) {
  if (!hasPaintGroupBinding(mesh)) return false;
  if (!mesh.geometry?.getAttribute('uv3')) return false;
  const record = sourceTrimRecordForMesh(mesh);
  if (!record) return false;
  if (mesh?.userData?.lo4fh6_role_recovery_blocked === 'original-nonpaint-shader') return record.masked_livery === true;
  if (!exteriorLiveryIdentity(mesh)) return false;
  // 半透明の材質（記録の alpha_mode が blend）には重ねない。切り抜きの材質（cutout。網の grille 等）は、重ねる層にも
  // 下の材質の切り抜きの画像を渡して穴を抜く（liveryOverlayMaterial の baseMaterial）。2026-12-09：利用者のゲームの画像で、
  // 3860 S-Cargo の前のハニカムの網（grille_001、穴の開いた板）とその奥の板（plastic_mgl）に、車体と同じ白の模様が
  // 載っていた。以前は網の穴をふさぐので重ねず、網・ハニカムの名前の部品も外していた（判断待ちの 3 件）。
  if (record.alpha_mode && record.alpha_mode !== 'cutout') return false;
  return originalMaterialDrawsLivery(record);
}

// 原本の材質のシェーダーが、利用者のペイントの模様を描く印を持つか（部品の色の記録の 1 件）
function originalMaterialDrawsLivery(record) {
  if (record?.masked_livery === true) return true;
  return PAINT_CAPABLE_SHADER_FAMILY.test(String(record?.shader_family || '').toLowerCase()) && record?.user_livery === true;
}

// 外装の車体の部品の名前（内装・内張り・ドアの枠・エンジンルーム等を除く）。確かめの口の (3) と同じ決まり
function exteriorLiveryIdentity(mesh) {
  const identity = meshIdentity(mesh);
  return isBodyPanelIdentity(identity) && !/interior|\/int|card|liner|jamb|engine|bay/.test(identity);
}

// 塗る場所に結び付いた部品（lo4fh6_material_binding_hash が 0 でない）。
function hasPaintGroupBinding(mesh) {
  const binding = String(mesh?.userData?.lo4_material_binding_hash || mesh?.userData?.lo4fh6_material_binding_hash
    || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || '');
  return Boolean(binding) && !/^0{16}$/.test(binding);
}

// 部品が結び付いた塗る場所の、ペイントの記録の状態（Python の paint_group_record_states）。無ければ null。
function paintGroupRecordForMesh(mesh) {
  const proof = renderContract?.named_paint_groups;
  if (proof?.schema !== 'lo4fh6.named-paint-groups.v1' || !proof.records_by_binding) return null;
  const binding = String(mesh?.userData?.lo4_material_binding_hash || mesh?.userData?.lo4fh6_material_binding_hash
    || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
  return proof.records_by_binding[binding] || null;
}

// 役割の補完で塗装に上げた、原本の材質が塗装でない部品（カーボンのバンパー等）のうち、結び付いた塗る場所の記録が
// 車体の地の色（Body）と別の物の、その記録の仕上げ（部品ごとの仕上げ sourceFinish と同じ形）。無ければ null。
// 以前は車体の地の色で塗っていた（Car 4277 の前バンパーは Body_SecondaryColor の CarbonFiberPolished なのに、
// Body の緑で塗られていた。2026-11-27）。記録が Body と同じ値の部品・メーカー指定色の部品は今までどおり。
function recoveredPaintGroupFinish(mesh) {
  if (mesh?.userData?.lo4_role_recovery !== 'trim_uv3_body' || !hasPaintGroupBinding(mesh)) return null;
  const record = paintGroupRecordForMesh(mesh);
  if (record?.state !== 'custom' || record.same_as_body === true || !record.finish) return null;
  if (!hasOriginalNonPaintShader(mesh)) return null;
  const binding = String(mesh.userData?.lo4_material_binding_hash || mesh.userData?.lo4fh6_material_binding_hash
    || mesh.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
  return Object.freeze({...record.finish, originalMaterialBindingHash: binding});
}

// 段階の表示の第 1 段（paint・first）で、部品の色の記録（body_trim_colors）がまだ届いていない。
function bodyTrimRecordsPending() {
  return (progressiveStage === 'first' || progressiveStage === 'paint') && !renderContract?.body_trim_colors;
}

// 役割の補完（trim → paint）を止める理由。空なら上げる。
// - original-nonpaint-shader：原本の材質のシェーダーが塗装でない。
// - body-trim-records-pending：第 1 段で記録がまだ無い。全件の撮影の 357 車種では、補完に当たる部品の 98%
//   （LOD0 の 12,565 のうち 12,359）が記録が届くと止める側なので、届くまでは止めて待つ（グリル等がいったん
//   ペイントの色で出て、部品の色の段で黒に変わらないようにする。2026-11-23）。記録で塗装と分かった部品だけが
//   部品の色の段で塗装に変わる。塗る場所に結び付いた部品は記録によらず上げるので、第 1 段から上げる。
// 段階に分けない開き方・部品の色の段から後は記録で決めるので、全部そろった後の結果は変わらない。
const ROLE_RECOVERY_BLOCK_REASONS = new Set(['original-nonpaint-shader', 'body-trim-records-pending']);
function roleRecoveryBlockReason(mesh) {
  if (isOriginalNonPaintShaderMaterial(mesh)) return 'original-nonpaint-shader';
  // 結び付いた塗る場所の記録の色が無効な部品は、原本のシェーダーが分かるまで（記録が届くまで）上げずに待つ。
  // 記録の仕上げがカーボンの部品も、部品の原本がカーボンか分かるまで待つ（2026-11-27）。
  if (bodyTrimRecordsPending()
      && (!hasPaintGroupBinding(mesh) || paintGroupRecordForMesh(mesh)?.state === 'default'
        || /carbonfiber/i.test(String(paintGroupRecordForMesh(mesh)?.finish?.finish_material_name || ''))))
    return 'body-trim-records-pending';
  return '';
}

function isBodyPanelIdentity(identity) {
  return [
    'body', 'bodywork', 'bodyshell', 'body_shell', 'shell', 'skin', 'panel', 'exterior',
    'hood', 'bonnet', 'door', 'fender', 'quarter', 'roof',
    'hatch', 'trunk', 'boot', 'decklid', 'deck_lid', 'rocker', 'sill', 'fascia', 'bumper'
  ].some(token => identity.includes(token));
}

function meshMaterialNameLower(mesh) {
  return String(mesh?.userData?.lo4_material_name || mesh?.userData?.lo4fh6_material_name || '').toLowerCase();
}

// 純正のペイント（工場のステッカー）の板。材質 livery_sticker（ID06_livery_sticker・livery_sticker_002 等）。
function isFactoryLiveryStickerMesh(mesh) {
  return /(^|_)livery_sticker(_\d+)?$/.test(meshMaterialNameLower(mesh).split('|')[0]);
}

// 窓の純正のステッカーの板で、材質名が livery_sticker でない物（2026-11-27）。窓の板のファイル（glass…Livery….modelbin）の
// 中で、純正の模様の塗る場所（Stripes。結び付けの値 4FF3746D9B055F1D は名前の FNV-1a 64）に結び付いたガラスの部品。
// Car 4277 の右後ろの窓の板 glassRRLivery_a は、下半分の材質名が CarPaint で、名前の判定にも部品の色の記録にも
// 当たらず、窓ガラスの外にもう 1 枚の暗いガラスとして描かれていた（下から見上げると、窓のステッカーの顔・ロゴが
// 黒く覆われた。左の窓の板は全部 Livery_sticker で、出していない）。ほかの板と同じく出さない。
const STRIPES_PAINT_GROUP_BINDING = '4FF3746D9B055F1D';
function isGlassLiverySheetMesh(mesh) {
  if (String(mesh?.userData?.lo4_role || '').toLowerCase() !== 'glass') return false;
  const binding = String(mesh.userData?.lo4_material_binding_hash || mesh.userData?.lo4fh6_material_binding_hash
    || mesh.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
  if (binding !== STRIPES_PAINT_GROUP_BINDING) return false;
  const source = String(mesh.userData?.lo4_source_entry || mesh.geometry?.userData?.lo4_source_entry
    || mesh.userData?.lo4fh6_source_entry || '').toLowerCase().replace(/\\/g, '/');
  return /(^|\/)glass[^/]*livery[^/]*\.modelbin$/.test(source);
}

// 原本の材質が純正のステッカー（livery_sticker.materialbin、シェーダー car_livery）の板の、部品の色の記録（模様の画像）。
// 材質名が carPaint_livery 等で名前の判定に当たらない板も、原本の材質で見分ける（2026-11-22、Car 1477）。
function factoryLiveryStickerRecord(mesh) {
  const proof = renderContract?.body_trim_colors;
  if (proof?.schema !== 'lo4fh6.body-trim-original-color.v1' || !proof.groups) return null;
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || mesh?.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  const record = /^[0-9a-f]{64}$/.test(sha) ? proof.groups[sha] : null;
  // 板のファイルの名前だけで板と分かった部品で、色の塗装の塗る場所に結び付く物は板にしない（2026-12-13）
  return record?.surface === 'factory_livery' && !plateByEntryOnColorSlot(mesh) ? record : null;
}

// 原本のメッシュの描く組（Bucket の旗。GLB の lo4fh6_original_bucket_bits。参照製品の読み方で 1＝不透明・2＝デカール・
// 4＝透明・8＝影・16＝影でない・32＝覆う割合の透明（alpha to coverage）。2026-11-29）。
// 全件の GLB では、2（デカール）の付いたメッシュは 1 つも無い。32 が付き 4 が無い組（ラベル・ねじ・バッジ・純正の模様の板等）は、
// ゲームでは不透明の組で深さを書き、透明度を MSAA の覆う割合にして描く。ページは、透明度の画像を持つ部品（ラベル等）を
// 透明の扱い（深さを書かず、距離の順に重ねる）で描いていたので、奥のガラス・半透明の樹脂との前後が入れ替わることがあった。
// この組の部品は、深さを書き覆う割合で抜く（描く組は Bucket の旗、抜き方のしきい値は材質の印＝切り抜きなら alphaTest。
// 材質の印は組の中での抜き方を決め、組そのもの（透明の順に入るか）は Bucket が決めるので、Bucket を先にする）。
// 下の面と同じ高さに貼られた記号なので、深さを書くと下の面と取り合うため、手前へ少しずらす。
// 4（透明）の組の BucketOrder（符号付きで −15〜+10）は使わない。全 705 車種の灯のガラスで形の外・内と突き合わせると、小さい方が
// 外側という読みは、同じ部品の中の値の違う組の約 73%（1983 のうち 1442）で合うだけで、逆の組も残る（2026-12-24）。灯の
// ガラスの順は形から決める（lampLensLayerOrder）。
const SOURCE_BUCKET_TRANSPARENT = 4;
const SOURCE_BUCKET_ALPHA_TO_COVERAGE = 32;
function sourceBucketAlphaPass(mesh, bodyTrim) {
  if (!bodyTrim || bodyTrim.lens || bodyTrim.carbon) return null;
  const bits = Number(mesh?.userData?.lo4fh6_original_bucket_bits ?? mesh?.geometry?.userData?.lo4fh6_original_bucket_bits);
  if (!Number.isInteger(bits) || !(bits & SOURCE_BUCKET_ALPHA_TO_COVERAGE) || (bits & SOURCE_BUCKET_TRANSPARENT))
    return null;
  // 透明度の画像を持つ部品だけ（平均の不透明度だけの部品は、覆う割合にすると網目の模様になる）
  if (!bodyTrim.alphaTexture && !bodyTrim.alphaMask) return null;
  const cutoff = Number(bodyTrim.surfaceOverrides?.alphaTest);
  const alphaTest = Number.isFinite(cutoff) && cutoff > 0 && cutoff < 1 ? cutoff : 0;
  return {key: `a2c${alphaTest}`, options: {transparent: false, depthWrite: true, opacity: 1, alphaTest,
    alphaToCoverage: true, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2}};
}

// 部品の原本の材質の記録（body_trim_colors.groups）。無ければ null。
function sourceTrimRecordForMesh(mesh) {
  const proof = renderContract?.body_trim_colors;
  if (proof?.schema !== 'lo4fh6.body-trim-original-color.v1' || !proof.groups) return null;
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || mesh?.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  return /^[0-9a-f]{64}$/.test(sha) ? proof.groups[sha] || null : null;
}

// 原本の材質が描かない材質（car_nodraw。specialcase/nodraw）の部品（2026-11-29）。データの側は visible = false の
// 記録を出していたが、ページが使っておらず、灰色の部品として描いていた（全件で 46 材質・46 車種。座席・ボンネット等）。
function sourceMaterialNoDraw(mesh) {
  const record = sourceTrimRecordForMesh(mesh);
  return record?.visible === false && record?.material_class === 'nodraw';
}

// 塗装の役割でも、塗る場所に結び付かず（結び付けの値が 0）原本の材質がカーボンの部品（2026-11-29。
// ULT_EvolutionCoupe_15 のミラー carPaint_1 は原本が car_carbonfiber で、名前で塗装の色にされていた）。部品として
// カーボンで描く（ペイントのステッカーはカーボンの印 masked_livery で重ねる）。
function sourcePaintRoleCarbonTrim(mesh) {
  if (String(mesh?.userData?.lo4_role || mesh?.userData?.lo4fh6_role || '').toLowerCase() !== 'paint') return false;
  return sourceTrimRecordForMesh(mesh)?.paint_role_unbound_carbon === true;
}

// 原本の材質が窓のシェーダー（car_window・car_window_limotint）なのに、GLB の役割が trim の部品（2026-12-08）。
// GLB の役割は部品の名前で窓を見分ける（glass で始まる名前だけ）ので、1397 Agera のエンジンの覆いの窓
// trunkGlass_a（材質は後ろの窓 glassR_a と同じ MatI、gls_window）が trim になり、窓の色 #a5b9b9 の不透明な板で
// 描かれて、ゲームでその窓に描かれるペイントの紋章の真ん中を隠していた。窓として描く（ペイントの模様は窓と同じく
// 原本の面の覆いで載る）。内側の面（名前に glass と int を含む：trunkGlassInt_a）は、役割 glass の内側の窓と同じく
// 描かない。ランプのレンズ（LAMP_GLASS_ENTRY の部品）は今までどおりレンズで描く。戻り値は 'glass'・'hidden'・null。
const WINDOW_SHADER_FAMILY = /^car_window/;
const INNER_GLASS_MESH = /glass[a-z0-9]*int|int[a-z0-9]*glass/;
function sourceWindowGlassTrimCategory(mesh) {
  if (String(mesh?.userData?.lo4_role || mesh?.userData?.lo4fh6_role || '').toLowerCase() !== 'trim') return null;
  const record = sourceTrimRecordForMesh(mesh);
  if (record?.surface !== 'glass' || !WINDOW_SHADER_FAMILY.test(String(record.shader_family || ''))) return null;
  const entry = String(mesh?.userData?.lo4_source_entry || mesh?.userData?.lo4fh6_source_entry
    || mesh?.geometry?.userData?.lo4_source_entry || '').replace(/\\/g, '/').toLowerCase();
  if (LAMP_GLASS_ENTRY.test(entry.split('/').pop() || '')) return null;
  const own = String(mesh?.userData?.lo4fh6_source_mesh_name || mesh?.userData?.lo4_source_mesh_name || '').toLowerCase();
  return INNER_GLASS_MESH.test(own) ? 'hidden' : 'glass';
}

// 窓として描く trim の部品（sourceWindowGlassTrimCategory）のうち、模様の UV（uv3）が車体の範囲（U が 0〜1。窓の面は
// U が 1〜2）にある物。ゲームは車体の面の模様をこの窓に描く（1397 のエンジンの覆いの窓：UV3 は U 0.74〜0.86 で、
// ふたの塗装 trunk_a の範囲の中。見本の画像で、紋章が窓の上にも続いて描かれている）。ガラスの材質は窓の面の地図しか
// 持たないので、車体の面の模様の層（liveryOverlayMaterial）を重ねる。
// 内装（計器・天井の操作盤・内張り・エンジンルーム等）の窓には重ねない。UV3 が 1 点に潰れた物（模様の UV を持たない）も除く。
// 窓の模様の色を窓の面の色へ混ぜる割合の倍率（原本の car_window の画素の段の定数 6.6667。2026-12-09）
const WINDOW_LIVERY_COLOR_GAIN = 6.6667;
// シェーダーの文に書く同じ値（ペイントによらない定数。文の数値の決まり：ペイントごとに変わる値は uniform で渡す）
const WINDOW_LIVERY_COLOR_GAIN_GLSL = '6.6667';
// 窓として描く部品に重ねる車体の模様の層の描く順（窓の材質 renderOrder 2 の後。2026-12-09）
const WINDOW_TRIM_LIVERY_RENDER_ORDER = 3;
const WINDOW_TRIM_INTERIOR = /interior|\/int|dash|gauge|console|overhead|card|liner|pillar|steering|seat|floor|engine|bay|visor|sunglass/;
function windowTrimDrawsBodyLivery(mesh) {
  if (mesh?.userData?.lo4WindowGlassTrim !== 'glass') return false;
  const where = `${meshIdentity(mesh)} ${normalizedSourceEntry(mesh.userData?.lo4_source_entry
    || mesh.userData?.lo4fh6_source_entry)}`;
  if (WINDOW_TRIM_INTERIOR.test(where)) return false;
  const uv3 = mesh.geometry?.getAttribute('uv3');
  if (!uv3?.count) return false;
  let low = Infinity;
  let high = -Infinity;
  for (let index = 0; index < uv3.count; index += 1) {
    const u = uv3.getX(index);
    if (!(u >= 0 && u < 1)) return false;
    low = Math.min(low, u);
    high = Math.max(high, u);
  }
  return high - low > 0.001;
}

// 純正のペイントの地の模様（描画の契約 stock_livery。2026-12-13）。工場出荷色の材質が車種の BaseLivery
// （シェーダー car_automotive_paint で、BaseColorAlpha_Texture に焼き込みの模様の画像を持つ）の車で、板と同じ条件
// （デザインの層が 0、記録がメーカー指定）のとき、その材質のスロット（Body・Hood・Mirror・Wing 等）に結び付いた
// 塗装の部品に、模様の画像を UV の CH1（GLB の TEXCOORD_0。純正の模様の板と同じ）でそのまま貼る（4145 の扉の「123」・
// フェンダーの輪の形が、扉・フェンダーの UV の範囲とそろう）。利用者のペイントの層は上に重なる。
// 純正の模様の材質がほかの項目（Stripes・Stripes2・Body_SecondaryColor 等）にある車は、契約の layers に項目ごとの
// 結び付きと画像が入る（2026-12-15。2574・2871・4090・4147・4197）。layers の無い古い契約は最上段の 1 つだけ。
function stockLiveryLayers() {
  const proof = renderContract?.stock_livery;
  if (proof?.schema !== 'lo4fh6.stock-livery.v1' || proof.visible !== true) return [];
  const layers = Array.isArray(proof.layers) && proof.layers.length ? proof.layers
    : [{bindings: proof.bindings, texture: proof.texture}];
  return layers.filter(layer => /^[0-9a-f]{64}\.png$/.test(String(layer?.texture?.file || ''))
    && Array.isArray(layer.bindings) && layer.bindings.length);
}
// 層の光り方の画像（rmao。R＝粗さ・G＝金属度。2026-12-15。4232 の模様は金属の赤）。色でない画像として読む。
function stockLiveryRmaoFile(layer) {
  const file = String(layer?.rmao?.file || '');
  return /^[0-9a-f]{64}\.png$/.test(file) ? file : '';
}
function stockLiveryTextureFiles() {
  return stockLiveryLayers().flatMap(layer => [String(layer.texture.file), stockLiveryRmaoFile(layer)]).filter(Boolean);
}
function stockLiveryRmaoFiles() {
  return stockLiveryLayers().map(stockLiveryRmaoFile).filter(Boolean);
}
// 模様の UV は 0〜1 を超えて繰り返す部品がある（4197 Miata の屋根・ボンネットの花柄は 2.7×3 程度。2026-12-15）。
// 端で止める（ClampToEdge）と範囲の外が端の色の帯に伸びるので、画像を繰り返しにする。
function stockLiveryRepeat(texture) {
  if (texture && (texture.wrapS !== THREE.RepeatWrapping || texture.wrapT !== THREE.RepeatWrapping)) {
    texture.wrapS = THREE.RepeatWrapping;
    texture.wrapT = THREE.RepeatWrapping;
    texture.needsUpdate = true;
  }
  return texture;
}
// 部品に貼る純正の模様（{texture, rmao, roughnessShift}）。結び付きが層に無ければ null。
function stockLiveryTextureForMesh(mesh) {
  const layers = stockLiveryLayers();
  if (!layers.length) return null;
  const binding = String(mesh?.userData?.lo4fh6_material_binding_hash || mesh?.userData?.lo4_material_binding_hash
    || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
  const layer = layers.find(item => item.bindings.includes(binding));
  const texture = layer ? sourceBodyTrimTextures.get(String(layer.texture.file)) || null : null;
  if (!texture) return null;
  const rmaoFile = stockLiveryRmaoFile(layer);
  const rmao = rmaoFile ? sourceBodyTrimTextures.get(rmaoFile) || null : null;
  const shift = Number(layer.rmao?.roughness_shift);
  return {texture: stockLiveryRepeat(texture), rmao: stockLiveryRepeat(rmao),
    roughnessShift: Number.isFinite(shift) ? Math.max(-1, Math.min(1, shift)) : 0,
    // 透明度で部品を切り抜く層（2026-12-22。材質の AlphaTransparencyBool が真。stock_livery.alpha_cutout_reference）
    cutout: layer.alpha_cutout === true,
    // カーボンの地に重ねる層（2026-12-26。4313）：模様を重ねない所に見せるカーボンの色。無ければ部品の地の色のまま
    ground: /^#[0-9a-f]{6}$/i.test(String(layer.ground_hex || '')) ? new THREE.Color(layer.ground_hex) : null};
}
// 純正の模様を貼った部品の数（機械の確かめ。2026-12-15）：結び付きごとに、塗装の部品の数と模様を貼った数。
// 画像があるのに 1 つも貼られない車（結び付きの違い・部品の扱いの違い）を撮影の道具で見つける。
// detail を真にすると、部品ごとの名前と UV（uv・uv1・uv2・uv3）の範囲も返す（UV の選び方の調べ）。
window.__lo4fh6StockLiveryAudit = (detail = false) => {
  const layers = stockLiveryLayers();
  const rows = {};
  scene.traverse(object => {
    if (!object.isMesh) return;
    const binding = String(object.userData?.lo4fh6_material_binding_hash || object.userData?.lo4_material_binding_hash
      || object.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
    if (!layers.some(layer => layer.bindings.includes(binding))) return;
    const row = rows[binding] || (rows[binding] = {meshes: 0, visible: 0, stock: 0, names: []});
    row.meshes += 1;
    if (object.visible) row.visible += 1;
    const materials = Array.isArray(object.material) ? object.material : [object.material];
    if (detail) {
      const uvs = {};
      for (const name of ['uv', 'uv1', 'uv2', 'uv3']) {
        const attribute = object.geometry?.getAttribute(name);
        if (!attribute) continue;
        let low = [Infinity, Infinity], high = [-Infinity, -Infinity];
        for (let i = 0; i < attribute.count; i += 1) {
          const u = attribute.getX(i), v = attribute.getY(i);
          low = [Math.min(low[0], u), Math.min(low[1], v)];
          high = [Math.max(high[0], u), Math.max(high[1], v)];
        }
        uvs[name] = [low, high].map(pair => pair.map(value => Math.round(value * 1000) / 1000));
      }
      (row.detail || (row.detail = [])).push({name: String(object.name || ''), count: object.geometry?.getAttribute('position')?.count || 0, uvs});
    }
    if (materials.some(material => material?.userData?.lo4StockLivery)) row.stock += 1;
    // シェーダーに模様の処理が入った数（描いた後に分かる。目印の文が無い材質では入らない）
    if (materials.some(material => material?.userData?.lo4StockLiveryApplied === true)) row.applied = (row.applied || 0) + 1;
    if (materials.some(material => material?.userData?.lo4StockLiveryRmaoApplied === true)) row.rmao = (row.rmao || 0) + 1;
    else if (row.names.length < 8) row.names.push(String(object.name || object.userData?.lo4fh6_source_mesh_name || ''));
  });
  return {layers: layers.length, files: stockLiveryTextureFiles(), bindings: rows};
};
// 車体の材質（sectionAwarePbrMaterial 等で作った物）に、純正の模様の画像を地の色として重ねる。工場出荷色の金属の層
// （lo4Factory*。地の色を材質の色へ寄せる）は、模様の色を塗り替えないよう切る。
// 層に光り方の画像（rmao）があれば、模様の透明度の分だけ粗さ（R＋Roughness_Shift）と金属度（G）をその値に寄せる
// （4232 Cayman WTA の模様は粗さ 0.22・金属度 0.74 で、ゲームでは金属の赤に見える。地の部分は変えない。2026-12-15）。
function addStockLiveryToMaterial(material, stock) {
  const texture = stock.texture;
  const rmao = stock.rmao || null;
  const compile = material.onBeforeCompile;
  const cacheKey = material.customProgramCacheKey;
  material.onBeforeCompile = (shader, renderer) => {
    compile?.call(material, shader, renderer);
    shader.uniforms.lo4StockLiveryMap = {value: texture};
    shader.uniforms.lo4StockRmaoMap = {value: rmao || texture};
    shader.uniforms.lo4StockRmaoEnabled = {value: rmao ? 1.0 : 0.0};
    shader.uniforms.lo4StockRoughnessShift = {value: stock.roughnessShift || 0};
    shader.uniforms.lo4StockCutout = {value: stock.cutout ? 1.0 : 0.0};
    shader.uniforms.lo4StockGround = {value: stock.ground || new THREE.Color(0, 0, 0)};
    shader.uniforms.lo4StockGroundEnabled = {value: stock.ground ? 1.0 : 0.0};
    if (shader.uniforms.lo4FactoryEnabled) shader.uniforms.lo4FactoryEnabled.value = 0.0;
    const vertexAnchor = '#include <worldpos_vertex>';
    const fragmentAnchor = 'lo4HasSelectedSlot = lo4SelectedSlot >= 0.0 ? 1.0 : 0.0;';
    if (!shader.vertexShader.includes(vertexAnchor) || !shader.fragmentShader.includes(fragmentAnchor)) {
      material.userData.lo4StockLiveryApplied = false;
      return;
    }
    material.userData.lo4StockLiveryApplied = true;
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>
      varying vec2 lo4StockLiveryUv;`).replace(vertexAnchor, `${vertexAnchor}
      lo4StockLiveryUv = uv;`);
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
      uniform sampler2D lo4StockLiveryMap;
      uniform sampler2D lo4StockRmaoMap;
      uniform float lo4StockRmaoEnabled;
      uniform float lo4StockRoughnessShift;
      uniform float lo4StockCutout;
      uniform vec3 lo4StockGround;
      uniform float lo4StockGroundEnabled;
      varying vec2 lo4StockLiveryUv;`).replace(fragmentAnchor, `${fragmentAnchor}
      vec4 lo4StockLivery = texture2D(lo4StockLiveryMap, lo4StockLiveryUv);
      // 切り抜く層：模様の透明度（A × 別の透明度の画像の R）が 0.5 を下回る画素は描かない（car_automotive_paint の
      // AlphaTransparencyBool。2026-12-22）。描く画素は模様の色そのもの
      if (lo4StockCutout > 0.5 && lo4StockLivery.a < 0.5) discard;
      diffuseColor.rgb = mix(mix(diffuseColor.rgb, lo4StockGround, lo4StockGroundEnabled), lo4StockLivery.rgb, lo4StockCutout > 0.5 ? 1.0 : lo4StockLivery.a);`);
    // 粗さ・金属度は three.js の材質の値を決める段（lights_physical_fragment）の直前で寄せる
    const lightsAnchor = '#include <lights_physical_fragment>';
    material.userData.lo4StockLiveryRmaoApplied = Boolean(rmao) && shader.fragmentShader.includes(lightsAnchor);
    if (material.userData.lo4StockLiveryRmaoApplied) {
      shader.fragmentShader = shader.fragmentShader.replace(lightsAnchor, `if (lo4StockRmaoEnabled > 0.5) {
        vec4 lo4StockRmao = texture2D(lo4StockRmaoMap, lo4StockLiveryUv);
        float lo4StockMask = clamp(lo4StockLivery.a, 0.0, 1.0) * (1.0 - lo4LiveryCoverage);
        roughnessFactor = mix(roughnessFactor, clamp(lo4StockRmao.r + lo4StockRoughnessShift, 0.04, 1.0), lo4StockMask);
        metalnessFactor = mix(metalnessFactor, lo4StockRmao.g, lo4StockMask);
      }
      ${lightsAnchor}`);
    }
  };
  material.customProgramCacheKey = () => `${cacheKey ? cacheKey.call(material) : ''}:stock-livery${rmao ? ':rmao' : ''}`;
  material.userData.lo4StockLiveryCutout = stock.cutout === true;
  material.userData.lo4StockLivery = true;
  material.needsUpdate = true;
  return material;
}

// 純正の模様の板の描く順（2026-12-15）。原本の板は覆う割合の透明の組（描く組の旗 32）で深さを書き、同じ面に重なる記号は
// 先に描いた物が残る（4145 FURSTY のフロントガラスの「12」は帯より先の三角形・先の材質で、ゲームでは帯の上に見える）。
// ページは板を深さを書かない半透明で描くので、同じ結果になるよう、部品の中の三角形の並びを逆にし（先の物を後に描く）、
// 部品どうしは原本の材質の番号の大きい物から描く。窓の板は窓のガラス（renderOrder 2）より後に描く（ガラスの色が帯に
// 重なって暗くならないように）。深さは比べないので、角度でちらつかない。
function stockPlateDrawOrder(mesh) {
  const geometry = mesh.geometry;
  if (geometry?.index && geometry.userData?.lo4PlateTrianglesReversed !== true) {
    const source = geometry.index.array;
    const reversed = new source.constructor(source.length);
    const count = source.length / 3;
    for (let t = 0; t < count; t += 1) {
      const from = (count - 1 - t) * 3;
      reversed[t * 3] = source[from];
      reversed[t * 3 + 1] = source[from + 1];
      reversed[t * 3 + 2] = source[from + 2];
    }
    geometry.setIndex(new THREE.BufferAttribute(reversed, 1));
    geometry.userData.lo4PlateTrianglesReversed = true;
  }
  const matI = Number(mesh.userData?.lo4fh6_original_matI_id ?? mesh.geometry?.userData?.lo4fh6_original_matI_id);
  const rank = Number.isInteger(matI) && matI >= 0 ? Math.min(matI, 99) : 0;
  const base = isGlassSheetSourceMesh(mesh) ? 3 : 1;
  mesh.renderOrder = base + 0.5 - rank * 0.001;
  // 板どうしの外・内による並べ直し（stockPlateLayerOrder）で使う組と、形で決まらないときの順
  mesh.userData.lo4PlateLayerGroup = base;
  mesh.userData.lo4PlateFallbackOrder = mesh.renderOrder;
}

// 純正の模様の板どうしの重なりの順を、原本の形で決める（2026-12-22。plate-layers.mjs）。ゲームは板を深さを書いて描き、
// 上に見せる板を約 1 mm 外へずらしてある（4354 XJ-S の「SPLIT SECOND」は紫の模様の 1 mm 外）。ページは深さを書かずに描く
// ので、外の板を後に描く。並べ直した板は、組の中の今までと同じ幅（base + 0.401〜0.5）に順に置く。
// 場所によって外・内が入れ替わる板の組（4147 の前のバンパーの帯等）は、三角形ごとに分けた欠片（plate-layers.mjs の
// splitPlate）にし、元の板は最初の欠片の三角形だけを描き、ほかの欠片は元の板の子（形の属性は共有、三角形の並びだけ別）にして
// 欠片ごとに順を付ける。子は表示・非表示・開け閉めを元の板に従う。やり直すときは子を外し、元の形に戻してから求める。
function stockPlateRestoreSplits(root) {
  const removed = [];
  root.traverse(child => {
    if (child.userData?.lo4PlateSplitPart) removed.push(child);
    else if (child.isMesh && child.userData?.lo4PlateSplitOriginal) {
      if (child.geometry !== child.userData.lo4PlateSplitOriginal) child.geometry?.dispose();
      child.geometry = child.userData.lo4PlateSplitOriginal;
      delete child.userData.lo4PlateSplitOriginal;
    }
  });
  for (const child of removed) {
    child.parent?.remove(child);
    child.geometry?.dispose();
  }
}
function stockPlateSplitGeometry(source, indices) {
  const geometry = new THREE.BufferGeometry();
  for (const [name, attribute] of Object.entries(source.attributes)) geometry.setAttribute(name, attribute);
  geometry.setIndex(new THREE.BufferAttribute(indices, 1));
  geometry.userData = {...source.userData};
  if (source.boundingBox) geometry.boundingBox = source.boundingBox.clone();
  if (source.boundingSphere) geometry.boundingSphere = source.boundingSphere.clone();
  return geometry;
}
// ランプの同じ部品のファイルの中のレンズを、形の内側から順に描くようにする（2026-12-24。lamp-lens-layers.mjs）。
// lenses はレンズの材質を付けたばかりのメッシュ（描く順は部品ごとの基準の値）。
function lampLensLayerOrder(root, lenses) {
  const items = [];
  const byEntry = new Map();
  for (const mesh of lenses) {
    const entry = String(mesh.userData?.lo4fh6_source_entry || mesh.userData?.lo4_source_entry || '');
    if (!entry || !mesh.geometry?.getAttribute('position')) continue;
    if (!byEntry.has(entry)) byEntry.set(entry, []);
    byEntry.get(entry).push(mesh);
  }
  root.updateMatrixWorld(true);
  const toCar = root.matrixWorld.clone().invert();
  const matrix = new THREE.Matrix4();
  const v = new THREE.Vector3();
  for (const [group, meshes] of byEntry) {
    if (meshes.length < 2) continue;
    for (const mesh of meshes) {
      const position = mesh.geometry.getAttribute('position');
      const positions = new Float32Array(position.count * 3);
      matrix.multiplyMatrices(toCar, mesh.matrixWorld);
      for (let i = 0; i < position.count; i += 1) {
        v.fromBufferAttribute(position, i).applyMatrix4(matrix).toArray(positions, i * 3);
      }
      items.push({key: mesh.uuid, group, mesh, positions, indices: mesh.geometry.index?.array ?? null});
    }
  }
  const {layers, relations} = orderLampLenses(items);
  for (const item of items) {
    const layer = Math.min(layers.get(item.key) ?? 0, LAMP_LENS_LAYER_MAX);
    if (layer) item.mesh.renderOrder -= layer * LAMP_LENS_LAYER_STEP;
  }
  // 確かめの口：比べたレンズの数・決めた組の数・下げたレンズ（撮影の道具が読む）
  window.__lo4fh6LampLensLayers = {lenses: items.length, relations: relations.length,
    moved: items.filter(item => layers.get(item.key) > 0).map(item => ({name: String(item.mesh.name || ''),
      entry: item.group, order: item.mesh.renderOrder}))};
}

function stockPlateLayerOrder(root) {
  stockPlateRestoreSplits(root);
  const plates = [];
  root.updateMatrixWorld(true);
  root.traverse(child => {
    if (!child.isMesh || !child.userData?.lo4fh6_factory_livery_sticker_shown || !child.visible) return;
    if (!Number.isFinite(child.userData.lo4PlateFallbackOrder)) return;
    const position = child.geometry?.getAttribute('position');
    const normal = child.geometry?.getAttribute('normal');
    if (!position || !normal || normal.count !== position.count) return;
    const positions = new Float32Array(position.count * 3);
    const normals = new Float32Array(position.count * 3);
    const v = new THREE.Vector3();
    const normalMatrix = new THREE.Matrix3().getNormalMatrix(child.matrixWorld);
    for (let i = 0; i < position.count; i += 1) {
      v.fromBufferAttribute(position, i).applyMatrix4(child.matrixWorld);
      positions[i * 3] = v.x; positions[i * 3 + 1] = v.y; positions[i * 3 + 2] = v.z;
      v.fromBufferAttribute(normal, i).applyMatrix3(normalMatrix).normalize();
      normals[i * 3] = v.x; normals[i * 3 + 1] = v.y; normals[i * 3 + 2] = v.z;
    }
    // 三角形の並び（分けるときに使う）。グループ（geometry.groups）を持つ形・並びの無い形は分けない
    const index = child.geometry.index;
    const indices = index && !child.geometry.groups?.length ? Uint32Array.from(index.array) : null;
    // 比べるのは同じ板のファイル（ModelBin）の板どうしだけ。別のファイル（車体とドア等）の板は別のパネルにあり、
    // 境目の頂点が近いだけで外・内の票がぶれる
    const entry = String(child.userData?.lo4fh6_source_entry || child.userData?.lo4_source_entry || child.uuid);
    plates.push({key: child.uuid, mesh: child, base: child.userData.lo4PlateLayerGroup,
      group: `${child.userData.lo4PlateLayerGroup}|${entry}`,
      fallbackOrder: child.userData.lo4PlateFallbackOrder, positions, normals, ...(indices ? {indices} : {})});
  });
  const result = plates.length > 1 ? orderStockPlates(plates)
    : {orders: new Map(), relations: [], changed: 0, splits: new Map()};
  const place = (mesh, found, base) => {
    mesh.renderOrder = base + 0.401 + found.index * (0.099 / Math.max(found.count - 1, 1));
  };
  const names = new Map(plates.map(plate => [plate.key, String(plate.mesh.name || '')]));
  const splitRows = [];
  for (const plate of plates) {
    const parts = result.splits.get(plate.key);
    if (parts?.length > 1) {
      const original = plate.mesh.geometry;
      plate.mesh.userData.lo4PlateSplitOriginal = original;
      parts.forEach((part, i) => {
        const found = result.orders.get(part.key);
        names.set(part.key, `${names.get(plate.key)}${part.key.slice(plate.key.length)}`);
        if (i === 0) {
          plate.mesh.geometry = stockPlateSplitGeometry(original, part.indices);
          if (found) place(plate.mesh, found, plate.base);
          return;
        }
        const piece = new THREE.Mesh(stockPlateSplitGeometry(original, part.indices), plate.mesh.material);
        piece.name = names.get(part.key);
        piece.castShadow = false;
        piece.receiveShadow = plate.mesh.receiveShadow;
        piece.userData = {lo4PlateSplitPart: true};
        piece.renderOrder = plate.mesh.renderOrder;
        if (found) place(piece, found, plate.base);
        plate.mesh.add(piece);
      });
      splitRows.push({name: names.get(plate.key), parts: parts.length,
        triangles: parts.map(part => part.indices.length / 3)});
      continue;
    }
    const found = result.orders.get(plate.key);
    if (found) place(plate.mesh, found, plate.base);
  }
  // 確かめの口：板の数・形で決めた組・並べ直した板・分けた板（撮影の道具が読む）
  window.__lo4fh6StockPlateLayers = {
    plates: plates.length,
    changed: result.changed,
    reordered: result.orders.size,
    splits: splitRows,
    relations: result.relations.map(row => ({a: names.get(row.a), b: names.get(row.b), relation: row.relation,
      aOver: row.aOver, bOver: row.bOver, ...(row.mixed ? {mixed: true} : {})})),
    orders: [...result.orders.keys()].map(key => ({name: names.get(key), index: result.orders.get(key).index})),
  };
}
// 窓の板のファイル（glassFLivery_a.modelbin 等）の部品か。結び付きは車によって Stripes・Stripes2 等と違う
// （3441 Tacoma は Stripes2）ので、ファイルの名前で見る。同じファイルの黒いガラスの帯（blackGlass）より後に描く。
function isGlassSheetSourceMesh(mesh) {
  const source = String(mesh?.userData?.lo4_source_entry || mesh?.geometry?.userData?.lo4_source_entry
    || mesh?.userData?.lo4fh6_source_entry || '').toLowerCase().replace(/\\/g, '/');
  return /(^|\/)glass[^/]*livery[^/]*\.modelbin$/.test(source);
}

// どの塗る場所にも結び付かない（Carbin の結び付けの値が 0 の）純正の模様の板か（2026-12-26）。車体のペイントと別の部品で、
// 後ろのウイングの板（4313 917 LH の wing_a）、車名・グレードのバッジ（1294 Syclone の扉の文字・3750 Pajero の
// フェンダーの文字）、注意書きのラベル等。ゲームのサムネイルでは、層のある別々のペイントでも同じ物が見える。
function isUnboundLiveryPlate(mesh) {
  return /^0{16}$/.test(String(mesh?.userData?.lo4fh6_material_binding_hash
    || mesh?.userData?.lo4_material_binding_hash || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || ''));
}

// 塗る場所に結び付かない板のうち、画像が全面で不透明の物（模様でなく、部品の表面そのもの）。深さを書き、影を落とす。
// 窓の板のファイルの物は、窓のガラスの後に重ねる今までの描き方のまま。
function isSolidLiveryPlate(mesh, record) {
  return record?.texture?.opaque === true && isUnboundLiveryPlate(mesh) && !isGlassSheetSourceMesh(mesh);
}

// 純正の模様を見せるか：デザインに層が無く、板に結び付く記録がメーカー指定のとき（描画の契約 factory_livery_stickers）。
// ゲームでは、層のあるデザインでは板の模様は見えない（Car 1477・4212 のサムネイル）。
function factoryLiveryStickerShown(mesh) {
  const record = factoryLiveryStickerRecord(mesh);
  if (!record?.texture?.file && !factoryLiveryStickerColorHex(record)) return false;
  // 塗る場所に結び付かない板は、ペイントに置き換わる相手が無いので、いつも原本の材質で描く（2026-12-26）
  if (isUnboundLiveryPlate(mesh)) return true;
  const proof = renderContract?.factory_livery_stickers;
  if (proof?.schema !== 'lo4fh6.factory-livery-sticker.v1' || proof.visible !== true) return false;
  const binding = String(mesh?.userData?.lo4fh6_material_binding_hash || mesh?.userData?.lo4_material_binding_hash || '')
    .toUpperCase();
  // 選んだ工場出荷色の項目の材質が NoDraw（シェーダー car_nodraw）の塗る場所の板は描かない（2026-12-22。4147 の
  // Stripes は色 0 だけ livery_sticker で、色 1〜4 は NoDraw。ゲームでは帯が色 0 にしか出ない）
  const nodraw = proof.nodraw_slot_bindings;
  if (Array.isArray(nodraw) && nodraw.includes(binding)) return false;
  return Array.isArray(proof.selected_bindings) && proof.selected_bindings.includes(binding);
}

// 純正の模様の板の艶（2026-12-22）。記録の factory_livery_surface（Python の _factory_livery_surface が car_livery の
// シェーダーの式で求めた粗さ・金属度）があれば、その値で上塗りの層は付けない（car_livery に上塗りの引数は無い）。
// 無い記録（古いキャッシュ・光り方の画像が読めない板）は、今までの近似（粗さ 0.3・上塗り 1・上塗りの粗さ 0.08）。
function factoryLiveryPlateSurface(record) {
  const surface = record?.factory_livery_surface;
  const roughness = Number(surface?.roughness);
  const metalness = Number(surface?.metalness);
  if (!Number.isFinite(roughness) || !Number.isFinite(metalness)) {
    return {key: 'approx', options: {roughness: 0.3, metalness: 0.0, clearcoat: 1.0, clearcoatRoughness: 0.08}};
  }
  const r = Math.max(0, Math.min(1, roughness));
  const m = Math.max(0, Math.min(1, metalness));
  return {key: `${r.toFixed(3)}:${m.toFixed(3)}`, options: {roughness: r, metalness: m, clearcoat: 0.0}};
}

// 板が結び付く塗る場所の項目の材質が純正の模様の層（stock_livery の layers）なら、その層で描く見た目
// （{file, texture, cutout, key, options}）。層に当たらなければ null（板の材質で描く。2026-12-23）。
// 層の材質は car_automotive_paint で、ClearCoatOnLiveryBool（既定は真）により模様の上にも上塗りが付く。上塗りの粗さは
// シェーダーの既定の 0（carpaint_livery は上書きしない）。地の粗さは板の記録の値（同じ既定の光り方の画像と
// Roughness_Shift −0.85 の式。無ければ 0.15）。金属度は 0。
function plateLayerLook(mesh, record) {
  const layer = stockLiveryTextureForMesh(mesh);
  if (!layer?.texture) return null;
  const binding = String(mesh?.userData?.lo4fh6_material_binding_hash || mesh?.userData?.lo4_material_binding_hash
    || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
  const source = stockLiveryLayers().find(item => item.bindings.includes(binding));
  const file = String(source?.texture?.file || '');
  if (!file) return null;
  const surface = Number(record?.factory_livery_surface?.roughness);
  const roughness = Number.isFinite(surface) ? Math.max(0, Math.min(1, surface)) : 0.15;
  return {file, texture: layer.texture, cutout: layer.cutout === true,
    key: `layer:${layer.cutout === true ? 'cut' : 'blend'}:${roughness.toFixed(3)}`,
    options: {roughness, metalness: 0.0, clearcoat: 1.0, clearcoatRoughness: 0.0}};
}

// 画像の割当が無く、MatI の値で一色に塗る板（記録の method が factory-livery-sticker-color）の色（#rrggbbaa、sRGB）。
// 原本の car_livery は BaseColorTextureSwitchBool が偽なら BaseColorColorParam の色だけで塗る（2026-12-22。4147 の三色の帯）
function factoryLiveryStickerColorHex(record) {
  if (record?.method !== 'factory-livery-sticker-color') return '';
  const hex = String(record.rgba_hex || '');
  return /^#[0-9a-f]{8}$/i.test(hex) ? hex : '';
}

// 板のファイル（*livery*.modelbin）の名前だけで板と分かった部品（材質名に livery・sticker を含まない）で、選ばれた
// 工場出荷色の項目の材質が色の塗装の塗る場所（契約 factory_livery_stickers.color_slot_bindings）に結び付く物は、
// ゲームではその色で塗られるので板にしない（2026-12-13。2577 F12tdf の Stripes は黄色）。
function plateByEntryOnColorSlot(mesh) {
  const name = meshMaterialNameLower(mesh);
  if (name.includes('livery') || name.includes('sticker')) return false;
  const bindings = renderContract?.factory_livery_stickers?.color_slot_bindings;
  if (!Array.isArray(bindings) || !bindings.length) return false;
  const binding = String(mesh?.userData?.lo4fh6_material_binding_hash || mesh?.userData?.lo4_material_binding_hash || '')
    .toUpperCase();
  return bindings.includes(binding);
}

// アンテナの部品（ファイルの中の部品の名前に antenna・aerial を含む）。車体の部品のファイルの中にあっても paint に上げない
// （Car 1477 のアンテナ bodyAntenna_a_LODS0 は body_a の中の blkplastic_mgl で、緑に塗られていた。2026-11-22）。
// ファイルの名前（bodyAntenna_a 等）では判定しない：多くの車で、同じファイルに給油口のふた等が入っている。
function isAntennaSourceMesh(mesh) {
  return /antenna|aerial/.test(String(mesh?.userData?.lo4fh6_source_mesh_name || mesh?.userData?.lo4_source_mesh_name || '')
    .toLowerCase());
}

// ペイントを載せない材質（CarPaintNoLivery・CarbonFiber_Paint_noLivery 等）。
function isNoLiveryMaterialMesh(mesh) {
  return meshMaterialNameLower(mesh).split('|')[0].includes('nolivery');
}

function meshCategory(mesh) {
  // 純正のステッカーの板（材質名 livery_sticker、または原本の材質が livery_sticker の carPaint_livery 等）。
  // デザインに層が無く、記録がメーカー指定なら、模様の画像で車体の上に重ねて描く（部品の扱い、2026-11-22）。
  // それ以外は出さない（ゲームでは利用者のペイントに置き換わる）。
  if (isFactoryLiveryStickerMesh(mesh) || factoryLiveryStickerRecord(mesh) || isGlassLiverySheetMesh(mesh)) {
    if (factoryLiveryStickerShown(mesh)) {
      mesh.userData.lo4fh6_factory_livery_sticker_shown = true;
      return 'trim';
    }
    mesh.userData.lo4fh6_factory_livery_sticker_hidden = true;
    return 'hidden';
  }
  // 原本の材質が描かない材質（car_nodraw）の部品は出さない。塗装の役割でも原本がカーボンで塗る場所に結び付かない部品は
  // 部品として描く（2026-11-29）。
  if (sourceMaterialNoDraw(mesh)) return 'hidden';
  if (sourcePaintRoleCarbonTrim(mesh)) return 'trim';
  // 原本が窓のシェーダーの trim の部品は窓として描く（2026-12-08、1397 のエンジンの覆いの窓）
  const windowTrim = sourceWindowGlassTrimCategory(mesh);
  if (windowTrim) {
    mesh.userData.lo4WindowGlassTrim = windowTrim;
    return windowTrim;
  }
  // ペイントを載せないカーボンで、塗装の記録に結び付かないものは、ほかのカーボンの部品と同じく部品として描く。
  if (isNoLiveryMaterialMesh(mesh) && meshMaterialNameLower(mesh).includes('carbon')
      && /^0{16}$/.test(String(mesh?.userData?.lo4_material_binding_hash || mesh?.userData?.lo4fh6_material_binding_hash || ''))) {
    mesh.userData.lo4fh6_no_livery_carbon_trim = true;
    return 'trim';
  }
  const declared = String(mesh.userData?.lo4_role || '').toLowerCase();
  // 原本材質の研究描画は、過去の名前由来 paint 復旧に優先させる。
  // 通常入口も原本ModelBin/MatI署名でアクセサリーを判定。未知素材は旧処理を保持。
  if (sourceAccessoryStandardAutoEnabled) {
    const accessory = sourceOriginalAccessoryStandardGate(mesh);
    if (accessory.ok) {
      mesh.userData.lo4fh6_source_accessory_compare = accessory.sourceRole;
      return accessory.category;
    }
    const nonPaint = sourceOriginalNonPaintTrimGuard(mesh);
    if (nonPaint.guard) {
      mesh.userData.lo4fh6_source_nonpaint_trim_guarded = nonPaint.originalMaterial;
      return 'trim';
    }
  }
  // ペイントに Mirror の記録があり、部品の結び付け（lo4fh6_material_binding_hash）が Mirror の
  // ミラーの部品の塗装面は、材質名（carPaint・CarPaint_a 等）によらずミラーのカバーとして投影から分け、
  // Mirror の記録の色で描く（Car 3072 POR_911GT3RS_18 の右ミラーは CarPaint_a で、材質名の判定に当たらず
  // 車体の色＋ステッカーの投影で描かれていた。ゲームのサムネイルは Mirror の記録の赤一色）。
  if (declared === 'paint' && namedMirrorPaintMesh(mesh)) {
    mesh.userData.lo4fh6_named_mirror_paint = true;
    return 'trim';
  }
  // 署名済みミラーカバーは通常入口でも投影から分離。工場色の仮選択は研究に限定。
  if (sourceAccessoryStandardAutoEnabled) {
    const mirrorGate = sourceMirrorHousingPaintStandardGate(mesh);
    if (mirrorGate.ok && declared !== 'hidden') {
      mesh.userData.lo4fh6_mirror_housing_source_compare = true;
      return 'trim';
    }
  }
  // 原本Shader研究GLBは従来のUV3/部品名によるpaint昇格より優先し、通常GLBは変更しない。
  const originalRole = sourceOriginalResearchMeshRole(mesh.userData, Boolean(mesh.geometry?.getAttribute('uv3')));
  if (originalRole !== null) return originalRole;
  // SideMarkerの透明レンズは窓ガラスではない。原本材質と部品が共に一致した研究時のみ別扱い。
  if (sourceNeutralResearch && sourceNeutralMaterialRole(mesh).role === 'marker_glass' && declared !== 'hidden') return 'trim';
  const identity = meshIdentity(mesh);
  const hasUv3 = Boolean(mesh.geometry?.getAttribute('uv3'));

  // FH6の車体材質には、独自Converterの保守的なPaint分類で名前を認識できないものがある。
  // 正しいLivery用TEXCOORD_3を持っていても中立Trimに分類されるため、
  // 明確に車体パネルと判定できる面だけを補完対象とする。
  // Lamp／Chrome／Interiorなど明示された材質は中立のまま維持する。
  if (
    declared === 'trim'
    && hasUv3
    && isBodyPanelIdentity(identity)
    && !isExplicitNonPaintIdentity(meshOwnIdentity(mesh))
    && !isExplicitNonPaintMaterialName(mesh)
    && !isAntennaSourceMesh(mesh)
  ) {
    // 原本の材質のシェーダーが塗装でない部品（と、第 1 段で記録がまだ無い部品）は上げず、部品で描く。
    // 画角・照明の箱（stableInspectionBounds）には今までどおり入れる（印 lo4fh6_role_recovery_blocked）。
    // 段の間で上げる・上げないが変わっても箱が変わらず、画角が動かないようにする。
    const blockReason = roleRecoveryBlockReason(mesh);
    if (blockReason) {
      mesh.userData.lo4fh6_role_recovery_blocked = blockReason;
      delete mesh.userData.lo4_role_recovery;
    } else {
      delete mesh.userData.lo4fh6_role_recovery_blocked;
      mesh.userData.lo4_role_recovery = 'trim_uv3_body';
      return 'paint';
    }
  }
  if (['paint', 'glass', 'hidden', 'dark', 'trim'].includes(declared)) return declared;
  if (
    identity.includes('gls_window')
    || identity.includes('gls_windshield')
    || identity.includes('glassflivery')
    || identity.includes('glass_livery')
    || identity.includes('windshield')
    || identity.includes('windsheild')
  ) return 'glass';
  if (hasUv3 && identity.includes('glass') && !identity.includes('blackglass') && !identity.includes('gls_clear')) {
    return 'glass';
  }
  if (identity.includes('carpaint') || identity.includes('car_paint')) return 'paint';
  if (identity.includes('shadow')) return 'hidden';
  if (
    identity.includes('blackglass')
    || identity.includes('gls_clear')
    || identity.includes('undercarriage')
    || identity.includes('tire')
  ) return 'dark';
  return 'trim';
}

function meshAllowedSides(mesh, category) {
  // ペイントを載せない材質には、どの面のペイントも貼らない（塗装だけ）。
  if (isNoLiveryMaterialMesh(mesh)) return 0;
  // 独自原本研究GLBで明示した許可0を全ガラス面許可に取り違えない。
  const researchSides = sourceOriginalResearchLiverySides(mesh.userData, category, SECTION_COUNT);
  if (researchSides !== null) return researchSides;
  const declared = Number(mesh.userData?.lo4_allowed_sides);
  if (Number.isInteger(declared) && declared > 0 && declared < (1 << SECTION_COUNT)) {
    return declared;
  }
  return category === 'glass' ? ALL_GLASS_SIDES : ALL_BODY_SIDES;
}

function meshProjectionSides(mesh) {
  const declared = Number(mesh.userData?.lo4_projection_sides);
  return Number.isInteger(declared) && declared >= 0 && declared < (1 << SECTION_COUNT)
    ? declared
    : 0;
}

function neutralSurfaceProfile(mesh, category) {
  const identity = meshIdentity(mesh);
  if (category === 'dark') return 'dark';
  if (mesh?.userData?.lo4fh6_named_mirror_paint === true && namedPaintGroup('Mirror'))
    return 'source_named_mirror_paint';
  if (sourceNeutralResearch) {
    const evidence = sourceNeutralMaterialRole(mesh);
    switch (evidence.role) {
      case 'mirror_surface': return 'bright_metal';
      case 'antenna_plastic':
      case 'antenna_rubber':
      case 'mirror_rubber':
      case 'mirror_plastic':
      case 'marker_plastic': return 'dark_trim';
      case 'mirror_metal': return 'bright_metal';
      case 'mirror_carpaint': {
        // ペイントの Mirror の記録（ミラーのカバーの色・仕上げ）があれば、その色で描く。
        // ゲームのサムネイルのミラーは Mirror の記録の色（Car 365 黄・2817 紺・3072 赤・3849 黒・
        // 4057 紫・4223 灰。カーボンはほぼ黒）で、メーカー指定色の 0 番（365 なら WR ブルー）ではない。
        // 部品の結び付け（lo4fh6_material_binding_hash）が別の塗る場所なら使わない。
        const namedMirror = namedPaintGroup('Mirror');
        const mirrorBinding = String(mesh?.userData?.lo4fh6_material_binding_hash
          || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
        if (namedMirror && (!mirrorBinding || mirrorBinding === String(namedMirror.binding_hash_hex || '').toUpperCase()))
          return 'source_named_mirror_paint';
        // Windows+Xbox目視で既受入のMirror OEM白プレビューを通常入口へ再接続。
        // 元ModelBin/MatI/UV3＋ManufacturerColors Mirror slot0色の両方を必須にし、
        // 署名ミラーカバーが不一致ならLiveryピンクへ黙って後退しない。
        const cover = sourceMirrorHousingPaintStandardGate(mesh);
        if (sourceAccessoryStandardAutoEnabled && cover.ok) {
          const proof = renderContract?.original_accessory_research;
          const factory = sourceMirrorFactoryStandardEligible(mesh, proof);
          if (!factory.ok) {
            // 車両原本に「Mirror selector0の工場色候補」が明示できないとき
            // だけ元GLBの材質を保持。非署名の色を他車種へ流用しない。
            // 署名付きのPalette契約が壊れている場合は従来どおり明示停止。
            if (!sourceMirrorOriginalMaterialRetentionAllowed(proof))
              throw new Error('原本Mirror標準色を検証できません: ' + factory.reason);
            mesh.userData.lo4fh6_mirror_factory_preview_unavailable = String(proof.unavailable_reason);
            return 'source_mirror_original_glb';
          }
          mesh.userData.lo4fh6_signed_mirror_factory_color = factory.colorHex;
          return factory.profile;
        }
        // 署名のない他のpaint面は従来経路から不用意に変更しない。
        return 'source_body_color';
      }
      case 'marker_reflector':
      case 'marker_glass': return 'indicator_lens';
    }
  }
  if (
    identity.includes('headlight')
    || identity.includes('headlamp')
    || identity.includes('foglight')
    || identity.includes('fog_lamp')
    || identity.includes('lamp_lens')
  ) return 'headlight_lens';
  if (
    identity.includes('taillight')
    || identity.includes('tail_lamp')
    || identity.includes('brakelight')
    || identity.includes('brake_lamp')
    || identity.includes('stoplamp')
  ) return 'taillight_lens';
  if (
    identity.includes('indicator')
    || identity.includes('turnsignal')
    || identity.includes('turn_signal')
    || identity.includes('signal_lamp')
    || identity.includes('blinker')
  ) return 'indicator_lens';
  // 出典の部品の名前（bumperFEmblem_a 等）より、メッシュの名前のグリル（grille_a_LODS0）を優先する
  // （Car 2270：グリルがエンブレムの判定に当たり、模様の無い金属一色で描かれていた）。
  const sourceMeshName = String(mesh?.userData?.lo4fh6_source_mesh_name || mesh?.userData?.lo4_source_mesh_name || '')
    .toLowerCase();
  if (/grill/.test(sourceMeshName) && !/chrome/.test(sourceMeshName)) return 'dark_trim';
  if (
    identity.includes('mirror')
    || identity.includes('chrome')
    || identity.includes('badge')
    || identity.includes('emblem')
    || identity.includes('muffler')
    || identity.includes('exhaust')
  ) return 'bright_metal';
  if (
    identity.includes('grille')
    || identity.includes('grill')
    || identity.includes('mesh')
    || identity.includes('vent')
  ) return 'dark_trim';
  if (
    identity.includes('interior')
    || identity.includes('seat')
    || identity.includes('dashboard')
    || identity.includes('dash')
    || identity.includes('steering')
    || identity.includes('handle')
    || identity.includes('cabin')
  ) return 'interior';
  if (
    identity.includes('bumper')
    || identity.includes('trim')
    || identity.includes('rubber')
    || identity.includes('molding')
    || identity.includes('wiper')
  ) return 'dark_trim';
  return 'trim';
}

// 車体の非塗装部品（樹脂・ゴム・内装・金属部品等）は、原本MatI→親MaterialBin→ShaderBinの色
// （Pythonの body_trim_default_color が求め、契約の body_trim_colors に入れる）で描く。
// 部品名から選んだ中立の灰色は、原本の色が反映されていない仮の色だった（NIS_SilviaKs_94の
// ボンネット左右 hoodCustom_a＝原本はほぼ黒の樹脂）。色の無い材質・ホイール・タイヤ・
// レンズ等の光学系プロファイルは従来どおり。光沢・金属度はプロファイルの値のまま。
// ランプの部品（headlight/taillight/indicator のレンズ用プロファイルになる部品）も、原本の色が
// 分かる枠・反射板は原本の色、原本がガラスのカバーはランプのレンズ（installLampLensFilter）にする。
const SOURCE_BODY_TRIM_PROFILES = new Set(['trim', 'dark_trim', 'interior', 'dark', 'bright_metal',
  'headlight_lens', 'taillight_lens', 'indicator_lens']);
// 記録の材質が金属か（参照先の名前・面・種類）。明るい金属に分けた部品でも、金属でなければ普通の部品の光沢で描く。
const BODY_TRIM_METAL_WORDS = /chrome|metal|alumin|steel|silver|gold|titanium|copper|mirror/;
function bodyTrimBaseProfile(record, profile) {
  if (SOURCE_LAMP_PROFILES.has(profile)) return 'trim';
  if (profile !== 'bright_metal') return profile;
  const path = String(record?.material_path || '').toLowerCase();
  const metal = record?.surface === 'mirror' || ['metal', 'chrome', 'mirror'].includes(record?.material_class)
    || BODY_TRIM_METAL_WORDS.test(path.split('\\').pop() || path);
  return metal ? 'bright_metal' : 'trim';
}
const SOURCE_LAMP_PROFILES = new Set(['headlight_lens', 'taillight_lens', 'indicator_lens']);
function sourceBodyTrimColor(mesh, profile, litLampBoxes = null) {
  if (!SOURCE_BODY_TRIM_PROFILES.has(profile)) return null;
  const proof = renderContract?.body_trim_colors;
  if (proof?.schema !== 'lo4fh6.body-trim-original-color.v1' || !proof.groups) return null;
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || mesh?.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  if (!/^[0-9a-f]{64}$/.test(sha)) return null;
  const partType = String(wheelMetadataForMesh(mesh, 'lo4_part_type') || '');
  const entry = String(mesh?.userData?.lo4_source_entry || mesh?.geometry?.userData?.lo4_source_entry || '')
    .toLowerCase();
  // ホイールは塗装の振り分け（wheelPaintMaterialOptions）で描く。ただしセンターキャップ・バッジ・エンブレム
  // （材質名 center_cap・wheel_badge・wheel_emblem、原本の材質 mfr_badge_ch1・mfr_wheel_badge_ch1）は、
  // 振り分けの色でなく材質の画像（メーカーのロゴ）で描く（2026-11-22。灰色の四角で描かれていた）。
  const wheelMaterial = String(mesh?.userData?.lo4fh6_material_name || mesh?.userData?.lo4_material_name
    || mesh?.geometry?.userData?.lo4fh6_material_name || '').toLowerCase();
  const wheelBadge = /center_?cap|badge|emblem/.test(wheelMaterial);
  if (partType === 'Tire') return null;
  if ((partType === 'WheelStyle' || /(^|\/)[^/]*(_wheel|tire)[^/]*\.modelbin$/.test(entry)) && !wheelBadge)
    return null;
  // トウフック（結び付けが TowHook の部品）は、ペイントの TowHook の記録の色で描く（2026-11-29）
  const towHook = towHookRecordTrimColor(mesh);
  if (towHook) return towHook;
  // キャリパーの塗装（材質 caliper_paint_front/rear）は、ペイントの Brakes の記録の色で描く
  // （ゲームのサムネイルのキャリパーは Brakes の記録の色：Car 1069 橙・2175 黄・3072/3227/3917/4223 赤。
  // 参照製品 car_model_renderer.cpp fallbackPaintHash も材質名の caliper を Brakes に結び付ける。参照のみ）。
  const brakes = namedPaintGroup('Brakes');
  if (brakes && /(^|\/)[^/]*caliper[^/]*\.modelbin$/.test(entry)) {
    const material = String(mesh?.userData?.lo4fh6_material_name || mesh?.userData?.lo4_material_name
      || mesh?.geometry?.userData?.lo4fh6_material_name || '').toLowerCase();
    if (material.startsWith('caliper_paint')) return {hex: 'brakes:' + brakes.hex, color: brakes.color};
  }
  const record = proof.groups[sha];
  // 原本の材質の色（original-body-mati-default）と、色を解けない材質に材質の種類から決めた既定の値（family-default、
  // 鏡・液晶・一部のランプのガラス等。灰色の仮の色の代わり）。
  if (!['original-body-mati-default', 'family-default'].includes(record?.color_origin)) return null;
  // 原本のベースカラーTextureが読めていれば、Texture×色合いで描く（読めなければ平均色）。
  const textureInfo = record.texture;
  const loadedTexture = textureInfo?.file ? sourceBodyTrimTextures.get(textureInfo.file) : null;
  if (record.surface === 'glass' || record.material_class === 'glass') {
    // 原本がガラスShaderのランプのカバー（GLBの役割はtrim）は、不透明な中立色でなくランプのレンズで描き、
    // 中の反射板・発光部が見えるようにする。部品は出典ModelBin名で判定（LAMP_GLASS_ENTRY）。
    const base = entry.split('/').pop() || '';
    if (!LAMP_GLASS_ENTRY.test(base)) return null;
    // ランプのレンズ（2026-11-23）：奥の色にガラスの色を掛け（色の付いた透明）、映り込みと覆う割合の分の色を足す。
    // 原本のガラスの色合い（GlassColorColorParam）が無ければ無色。点いた灯の前の色付きのレンズは、その色で光らせる。
    const glassHex = String(record.glass_rgba_hex || '');
    const tint = /^#[0-9a-f]{8}$/i.test(glassHex) ? glassHex.slice(0, 7).toLowerCase() : '#ffffff';
    const coverage = lampLensCoverage(record);
    const emission = lampEmission(record);
    const glow = lampLensGlow(mesh, tint, litLampBoxes);
    // レンズの溝（原本の BackNormal_Texture。2026-11-23）
    const normal = lampTextureInfo(mesh, record.normal_texture);
    // 内側の溝の面も映すのは car_glass_detailed だけ（原本の car_glass は外側の面の 1 層。2026-12-24）
    const back = record.shader_family === 'car_glass_detailed';
    const inner = !LAMP_OUTER_GLASS_ENTRY.test(base);
    return {hex: `lamp-lens:${tint}:${coverage.toFixed(3)}${back ? ':2' : ''}`
      + (emission ? `:e${emission.hex}:${emission.intensity}` : '') + (glow ? `:g${glow.hex}:${glow.intensity}` : '')
      + (normal ? `:n${normal.key}:${normal.intensity}` : ''),
      lens: {tint, coverage, emission, glow, normal, back, inner}};
  }
  // ミラーの鏡（データの側が surface = mirror にした材質）。景色を映す金属で描く（色を解けず灰色だった）。
  if (record.surface === 'mirror') {
    const mirrorHex = String(record.rgba_hex || '#c9d3dcff');
    if (!/^#[0-9a-f]{8}$/i.test(mirrorHex)) return null;
    const metalness = boundedMaterialValue(record.metalness, 0.9);
    const roughness = boundedMaterialValue(record.roughness, 0.03);
    return {hex: `mirror:${mirrorHex.toLowerCase()}:${metalness}:${roughness}`,
      color: Number.parseInt(mirrorHex.slice(1, 7), 16), surfaceOverrides: {metalness, roughness, envMapIntensity: 1.2},
      baseProfile: 'bright_metal'};
  }
  if (SOURCE_LAMP_PROFILES.has(profile) && !/^#[0-9a-f]{8}$/i.test(String(record.rgba_hex || ''))) return null;
  // ランプの発光部は、原本の色と Texture で不透明に描く（Car 2270 の丸目 4 灯。原本の描画区分は不透明）。
  // テールランプの赤・ウインカーの橙は、前のレンズ（色付きのガラス）が奥の色に掛ける色で出す（2026-11-23）。
  // ただし同じ置き場所（Scene/Exterior/SecondaryLights 等）に原本のランプのガラスの記録が無い車は、発光部の白の上に
  // 色が乗らないので、従来のレンズ用プロファイル（テールランプの赤等）を保つ。
  const lampMaterial = String(mesh?.userData?.lo4fh6_material_name || mesh?.userData?.lo4_material_name || '')
    .toLowerCase();
  const headlampEmitter = profile === 'headlight_lens'
    && /(^|\/)[^/]*head(light|lamp)[^/]*\.modelbin$/.test(entry)
    && !/turn|indicator|signal|amber|blinker/.test(lampMaterial);
  if (SOURCE_LAMP_PROFILES.has(profile) && record.emissive === true && !headlampEmitter
      && !lampGlassFolders(proof).has(entryFolder(entry))) return null;
  // 展示の場面で点いている灯（前照灯・尾灯）の発光（記録の emission_trigger で決める）。
  // 点いている灯は、原本の光り方の模様（emission_texture）で光らせる（2026-11-23。全体が同じ明るさで光っていた）
  // プロジェクターのレンズ（car_lens。不透明な面で描く）は、すぐ奥の発光部が点いていれば、その色で光らせる
  const lit = lampEmission(record)
    || (record.material_class === 'lens' ? lampProjectorGlow(mesh, litLampBoxes) : null);
  const emissionMap = lit && !lit.projector ? lampTextureInfo(mesh, record.emission_texture) : null;
  const emission = lit ? {...lit, map: emissionMap} : null;
  const emissionKey = emission ? `:e${emission.hex}:${emission.intensity}${emissionMap ? ':m' + emissionMap.key : ''}` : '';
  const hex = String(record.rgba_hex || '');
  if (!/^#[0-9a-f]{8}$/i.test(hex)) return null;
  // ラベル（内装の記号等）は透明部分が多いため、原本Textureの平均の不透明度で半透明に描く。
  const opacity = Number(record.opacity);
  const translucent = Number.isFinite(opacity) && opacity > 0 && opacity < 0.95;
  const tint = String(textureInfo?.tint_rgba_hex || '');
  const overrides = bodyTrimSurfaceOverrides(record, profile, lampMaterial, entry);
  // 灯の中の金属の色の倍率（キーには overrides の文字で入る）
  const innerShade = Number(overrides?.lampInnerShade);
  const shade = color => Number.isFinite(innerShade) ? scaleColorNumber(color, innerShade) : color;
  const alphaMask = bodyTrimAlphaMask(record);
  const baseProfile = bodyTrimBaseProfile(record, profile);
  // 発光部・反射板の色にガラスの色を掛けることはしない（2026-11-23。前のレンズが奥の色に掛けるので、掛けると 2 重になる）。
  // 部品の凹凸（原本の Normal_Texture。網・ハニカムのへこみ、エンブレムの浮き彫り等。2026-11-23）
  const normal = lampTextureInfo(mesh, record.normal_texture, PART_NORMAL_SCALE);
  // 部品の光り方（原本の RoughMetalAO：R＝粗さ・G＝金属度・B＝陰。2026-11-29）
  const rmao = partRmaoInfo(mesh, record, overrides);
  const overrideKey = (overrides ? ':' + JSON.stringify(overrides) : '') + `:bp:${baseProfile}`
    + (alphaMask ? `:mask:${alphaMask.file}:${alphaMask.channel}:${alphaMask.uvChannel}:${alphaMask.repeat.join('x')}`
      + (alphaMask.rotation ? `:r${alphaMask.rotation}` : '') : '')
    + emissionKey + (normal ? `:n${normal.key}:${normal.intensity}` : '') + (rmao ? `:rmao:${rmao.key}` : '');
  const carbon = carbonWeaveInfo(record);
  if (carbon) {
    // 織り目の法線・光り方の向き・上塗り（2026-11-27）。部品の材質の値（切り抜き等）は今までどおり後から重ねる。
    const carbonSurface = {...carbon.surface, ...(materialOverrides(overrides) || {})};
    const carbonKey = `:r${carbon.rotation}` + (carbon.normal ? `:n${carbon.normal.key}:${carbon.normal.intensity}` : '')
      + `:s${Object.values(carbon.surface).join(',')}`;
    return {hex: `carbon:${carbon.file}:${carbon.channel}:${carbon.repeat.join('x')}:${carbon.tintA}:${carbon.tintB}${carbonKey}${overrideKey}`,
      color: 0xffffff, texture: carbon.texture, channel: carbon.channel, repeat: carbon.repeat, rotation: carbon.rotation,
      carbon, surfaceOverrides: carbonSurface, baseProfile, emission, normal: carbon.normal || normal};
  }
  if (loadedTexture && /^#[0-9a-f]{8}$/i.test(tint) && [0, 1].includes(textureInfo.uv_channel)) {
    const channel = textureInfo.uv_channel;
    const attribute = channel === 0 ? 'uv' : 'uv1';
    if (mesh?.geometry?.getAttribute(attribute)) {
      // ラベルの記号は Texture の α で抜く（平均の不透明度は使わない）。
      const alphaTexture = textureInfo.alpha === true;
      // 画像の向き（原本の UV_Orientation。キー hex に入る。2026-11-29）
      const rotation = partTextureRotation(textureInfo);
      return {hex: `tex:${textureInfo.file}:${channel}:${textureInfo.repeat}:${tint.toLowerCase()}${alphaTexture ? ':alpha' : ''}`
        + `${rotation ? ':r' + rotation : ''}${overrideKey}`,
        color: shade(Number.parseInt(tint.slice(1, 7), 16)), opacity: !alphaTexture && translucent ? opacity : null,
        texture: loadedTexture, channel, repeat: textureInfo.repeat, alphaTexture, surfaceOverrides: materialOverrides(overrides),
        alphaMask, baseProfile, emission, normal, rmao, ...(rotation ? {rotation} : {})};
    }
  }
  return {hex: hex.toLowerCase() + (translucent ? ':a' + opacity.toFixed(2) : '') + overrideKey,
    color: shade(Number.parseInt(hex.slice(1, 7), 16)), opacity: translucent ? opacity : null,
    surfaceOverrides: materialOverrides(overrides), alphaMask, baseProfile, emission, normal, rmao};
}

// 部品の光り方（データの側の part_rmao。car_standard・_coated・_emissive・_fabric。2026-11-29）。
// - 全面ほぼ同じ画像は値（roughness・metalness・ao）だけ、違えば画像（texture：BC のまま渡す画像・UV・繰り返し・向き）。
// - 粗さ：R を Roughness_Shift で 0（負）か 1（正）の側へ |shift| の割合だけ寄せる（mix(R, step(0, shift), |shift|)。
//   参照製品のシェーダーの読み方と同じ。足して切る形だと、shift の大きい材質で模様の粗さの差が消える）。
// - 金属度：G。陰：B を AoScale の強さで、景色の光（映り込み・まわりの光）にだけ掛ける。値だけの陰は使わない
//   （全面が同じ陰の材質は、ほとんどが 1）。
// - 灯の中の金属・色を解けない材質の既定値など、粗さ・金属度を決めてある部品（overrides）と、カーボンは今までどおり。
// - 画像を読めていない・UV が無い部品は値も使わない（今までどおり役割の光り方）。
function partRmaoInfo(mesh, record, overrides) {
  const rmao = record?.part_rmao;
  if (!rmao || typeof rmao !== 'object' || record?.carbon_weave) return null;
  if (overrides && ('roughness' in overrides || 'metalness' in overrides)) return null;
  const shift = Math.max(-1, Math.min(1, Number(rmao.roughness_shift) || 0));
  const aoScale = Number.isFinite(Number(rmao.ao_scale)) ? Math.max(0, Math.min(1, Number(rmao.ao_scale))) : 1;
  if (rmao.texture) {
    const map = lampTextureInfo(mesh, rmao.texture, 1);
    if (!map) return null;
    return {map, shift, aoScale, key: `${map.key}:${shift}:${aoScale}`};
  }
  const value = name => (Number.isFinite(Number(rmao[name])) ? Math.max(0, Math.min(1, Number(rmao[name]))) : null);
  const rough = value('roughness');
  const metal = value('metalness');
  if (rough === null || metal === null) return null;
  const roughness = Number((rough + (Number(shift >= 0) - rough) * Math.abs(shift)).toFixed(4));
  return {roughness: Math.max(0.02, roughness), metalness: metal, key: `v${roughness}:${metal}`};
}

// 部品の材質へ光り方の値・画像を渡す（material の値。surfaceOverrides より前に置き、灯の決まりが優先する）。
function partRmaoMaterialOptions(rmao) {
  if (!rmao) return {};
  if (!rmao.map) return {roughness: rmao.roughness, metalness: rmao.metalness};
  const view = lampTextureView(rmao.map);
  return {roughness: 1.0, metalness: 1.0, roughnessMap: view, metalnessMap: view,
    // 法線の画像の無い部品にも平らな法線の画像を渡す（部品の法線の画像があれば、後ろの指定で置き換わる）。
    ...partRmaoFlatNormalOptions(rmao.map.channel),
    ...(rmao.aoScale > 0 ? {aoMap: view, aoMapIntensity: rmao.aoScale} : {})};
}

// 光り方の画像を持つ部品の、平らな法線の画像（UV の番号ごとに 1 つ。画像の実体は flatDetailNormal と共有）。
// three.js は法線の画像の有無でシェーダーを分けるので、光り方の画像の部品は「法線あり」の 1 種類にそろえる
// （2026-11-29。初めて開く車で 1 台 1〜2 個のシェーダーが減る）。平らな画像の向きの差は 0.3 度ほどで見えない。
const partRmaoFlatNormals = new Map();
function partRmaoFlatNormalOptions(channel) {
  if (![0, 1].includes(channel)) return {};
  let view = partRmaoFlatNormals.get(channel);
  if (!view) {
    view = flatDetailNormal().clone();
    view.channel = channel;
    view.needsUpdate = true;
    partRmaoFlatNormals.set(channel, view);
  }
  return {normalMap: view, normalScale: new THREE.Vector2(1, 1)};
}

// 光り方の画像の読み方（three.js の既定は粗さ＝G・金属度＝B・陰＝R）を、原本の R＝粗さ・G＝金属度・B＝陰に替え、
// 粗さに Roughness_Shift を当てる。シェーダーは 1 種類だけ足す（shift は uniform）。ほかの差し替え（切り抜き等）の後に呼ぶ。
function installPartRmao(material, rmao) {
  if (!rmao?.map) return;
  const previous = material.onBeforeCompile;
  const previousKey = material.customProgramCacheKey;
  material.onBeforeCompile = (shader, renderer) => {
    if (previous) previous(shader, renderer);
    shader.uniforms.lo4PartRoughnessShift = {value: rmao.shift};
    shader.fragmentShader = 'uniform float lo4PartRoughnessShift;\n' + shader.fragmentShader
      .replace('#include <roughnessmap_fragment>',
        'float roughnessFactor = roughness;\n#ifdef USE_ROUGHNESSMAP\n'
        + '  float lo4PartRough = texture2D( roughnessMap, vRoughnessMapUv ).r;\n'
        + '  roughnessFactor = mix( lo4PartRough, step( 0.0, lo4PartRoughnessShift ), abs( lo4PartRoughnessShift ) );\n'
        + '#endif')
      .replace('#include <metalnessmap_fragment>',
        'float metalnessFactor = metalness;\n#ifdef USE_METALNESSMAP\n'
        + '  metalnessFactor *= texture2D( metalnessMap, vMetalnessMapUv ).g;\n#endif')
      .replace('texture2D( aoMap, vAoMapUv ).r', 'texture2D( aoMap, vAoMapUv ).b');
  };
  material.customProgramCacheKey = () => `${previousKey.call(material)}-lo4-part-rmao-v1`;
  material.userData.lo4PartRmao = {shift: rmao.shift, aoScale: rmao.aoScale};
}

// 材質へ渡す値（ページだけの印 lampInnerShade を除く）。
function materialOverrides(overrides) {
  if (!overrides || !('lampInnerShade' in overrides)) return overrides;
  const {lampInnerShade: _shade, ...rest} = overrides;
  return rest;
}

// 0xRRGGBB の色を倍にする（sRGB の値のまま。0〜1 の倍率）。
function scaleColorNumber(color, factor) {
  return [16, 8, 0].reduce((out, shift) => out | (Math.round(((color >> shift) & 255) * factor) << shift), 0);
}

// ---- ランプ（2026-11-23） ----
// 発光のきっかけ（記録の emission_trigger。原本の Emissive_TriggerCarLightParam）のうち、展示の場面で点けるものと、
// 点けたときの明るさ（トーンの写しの前の発光の強さ）。値の意味は原本に名前が無いので、部品の置き場所と Xbox の画像
// から読んだ（Car 3960 の Xbox の画像：前照灯が温かい白に光り、後ろの下の四角が赤く光る。ハイマウント・後退灯・
// フォグ・前の車幅灯は光っていない）。
// - 13：前照灯（3960 の前照灯の発光部と電球。各車の headlight の発光部）。
// - 69：尾灯と制動灯を兼ねる灯（3960 の後ろの下の四角。光る画像の名前が brake_illum）。
// - 32：尾灯だけの灯（Starlet・488 の尾灯。同じ灯の 69 より原本の強さが小さい）。
// - 71：前照灯（60 台の調べで前照灯の ModelBin だけに付く。8 台は前照灯の発光部が 71 だけ）。
// - 前照灯の発光部に 13・71 が無い車（調べた 60 台中 13 台。FER_488Pista_19 の発光部は 70 だけ、BMW_M4_21 は 15 だけ）は、
//   前照灯の ModelBin の発光部の 15（LED の帯・車幅灯など。白か橙）、それも無ければ 70 を前照灯として点ける
//   （LAMP_LOOK.headFallbackTriggers。同じ番号でもフォグ・尾灯・ミラーの物は点けない）。
// 点けないもの：0（各車のハイマウント＝制動灯だけ）、1（透明のレンズの奥＝後退灯）、17（ハイビームの画像）、
// 18・70（フォグ）、20・21（左右のウインカー）、47（番号灯）、72（3960 の前の車幅灯）ほか。
// ランプの見え方の値は、場面の照明に合わせて決めた値なので、この 1 か所にまとめる（照明を切り替えるときはここを替える）。
// - litTriggers：点けるきっかけ → 発光の強さ（トーンの写しの前）。発光は原本の光り方の模様（emission_texture）を
//   掛けるので、模様の明るい所だけが光る。点いた前照灯の中の梨地の金属は litInnerReflectance で暗くする（模様が無く
//   発光を全体に強くすると、中が白い塊になり奥の反射板の形が見えなかった。Xbox では点いていても反射板の形が見える）。
//   3960 の前照灯の平均：Xbox 186,174,158・模様とレンズの溝あり 0.6（中 0.25 倍）で 179,170,163（模様なし 0.12 で
//   203,190,179）。尾灯は 1.6（制動灯の画像の縦の筋の間が暗くなる分を上げる。下の四角 223,6,7、Xbox 253,1,0）。
// - lensGlow：色付きのレンズの奥の灯が点いているときの、レンズの光り（レンズの色で）。レンズは奥の色にレンズの色を
//   掛けるので、奥がどれだけ明るくてもレンズの色の明るさまでしか出ない（赤なら 6 割）。原本では強い発光（尾灯 64 等）が
//   レンズを通っても赤く飽和して見える（3960 の Xbox の画像で 253,1,0）。
// - lensRoughness：レンズの表面の滑らかさ。映り込みは原本のガラスのシェーダーと同じ 2 層（installLampLensFilter）。
//   以前は映り込みの全体を 0.4 倍にし、外側の面にも溝の法線を当てていたので、部屋が映らなかった（2026-12-24、Car 368）。
// - lensBackdrop：レンズの奥の明るさの見積もり（画面の値 0〜1）。合成は画面の色（sRGB の値）で足すので、奥が明るい所
//   では映り込みが実際より強く足されていた（Car 3227 の 488 の寝た前照灯が白くなった原因）。奥がこの明るさのときに、
//   線形の光で足した結果と同じになる分だけを足す。
// - innerReflectance：灯の中の金属（めっき・反射板・梨地の発光部）の色の倍率。灯の中は殻とレンズに囲まれて景色の光が
//   届きにくいので、金属の色（＝映り込みの強さ）を下げる。下げないと灯の中が車体より明るく白く見えた（3960 の
//   フォグの奥：Xbox 平均 100・下げない形 145）。Three.js r185 では景色を場面から受け取る材質の envMapIntensity は
//   効かない（applyReflectionStrength の説明）ので、色で下げる。
// - lensNormalScale：レンズの溝の法線の強さ（原本の BackNormal_Intensity_floatVal に掛ける倍率）。
// - litInnerReflectance：点けるきっかけごとの、梨地の金属の発光部の色の倍率（無ければ innerReflectance）。
//   点いた前照灯（13・71・代わりの 15・70）は 0.25（尾灯の 69・32 は発光が強くレンズの色で光るので、
//   innerReflectance のまま）。
// - projectorGlow・projectorReach：点いた発光部のすぐ奥にあるプロジェクターのレンズ（car_lens）の光りの強さ（発光部の
//   強さ 1 まで）と、奥とみなす距離（m。lampProjectorGlow）。
// - headReferenceIntensity・headStrengthMax：前照灯の原本の強さ（Emissive_Intensity_floatVal）が基準（3960 の前照灯の
//   2.828）より強ければ、発光を基準に対する比で強める（上限 6 倍。基準以下は今までどおり）。以前は 1 以上を同じ明るさに
//   していたので、光り方の模様（周りが暗い光の広がりの画像）を掛けると、原本で強い前照灯（HON_CivicTypeR_15 の 22.6・
//   CHE_CorvetteZR1_09 の 32：ゲームでは模様の暗い所まで白く飽和する）が、3960（2.8）と同じ弱さになり、点いて見えな
//   かった。3960 は今のまま。
const LAMP_LOOK = Object.freeze({
  litTriggers: new Map([[13, 1.2], [71, 1.2], [69, 1.6], [32, 1.6]]),
  headFallbackTriggers: [15, 70],
  headFallbackIntensity: 1.2,
  headReferenceIntensity: 2.828,
  headStrengthMax: 6,
  projectorGlow: 0.5,
  projectorReach: 0.03,
  lensGlow: 0.2,
  lensRoughness: 0.03,
  lensBackdrop: 0.5,
  innerReflectance: 0.6,
  litInnerReflectance: new Map([[13, 0.25], [71, 0.25], [15, 0.25], [70, 0.25]]),
  lensNormalScale: 0.5,
  // 回転灯（部品の選択肢の屋根の灯。ModelBin は lightbar_blue_modern_a 等）：左右が別のきっかけ（49・50。交互に点滅する
  // 灯）で、色はガラスの側にある（青 #1e1eff・琥珀 #cf7500）。展示では両方を点けたままにする（2026-12-03）
  lightbarTriggers: [49, 50],
  lightbarGlass: 1.0,
  // 無色のレンズの光り（2026-12-10）：点いた灯を覆う無色のレンズ（前照灯の透明なカバー）を、灯の光が当たって光るように
  // 光らせる（Xbox の夜の画像では、前照灯のレンズの帯が暖かい黄色に光り、真上からも見える）。色はその車の前照灯の光の色
  // （car_lights の前照灯のいちばん強い灯の色。carHeadLightHex。無ければ白）、強さは暗い時刻の量（lampGlowAmount）を掛ける
  // （標準・昼・夕方は 0 で今までと同じ）
  clearLensGlow: 0.5,
});
const LIT_LAMP_TRIGGERS = LAMP_LOOK.litTriggers;
// 前照灯の ModelBin の名前（headlightL_a・headlightRBulbs_a 等）。
const HEAD_LAMP_ENTRY = /head(?:light|lamp)/;
const HEAD_LAMP_TRIGGERS = new Set([13, 71]);

// 前照灯の代わりに点けるきっかけ（車ごとに 1 回）：前照灯の ModelBin の発光部（emissive）に 13・71 が無ければ、
// headFallbackTriggers の先にある物。あれば null。
const headFallbackTables = new WeakMap();
function headFallbackTrigger(proof) {
  if (!proof?.groups) return null;
  if (headFallbackTables.has(proof)) return headFallbackTables.get(proof);
  const found = new Set();
  for (const record of Object.values(proof.groups)) {
    if (record?.emissive !== true) continue;
    const base = String(record.source_modelbin || '').replace(/\\/g, '/').toLowerCase().split('/').pop() || '';
    if (HEAD_LAMP_ENTRY.test(base)) found.add(Number(record.emission_trigger));
  }
  const fallback = [...HEAD_LAMP_TRIGGERS].some(trigger => found.has(trigger)) ? null
    : LAMP_LOOK.headFallbackTriggers.find(trigger => found.has(trigger)) ?? null;
  headFallbackTables.set(proof, fallback);
  return fallback;
}

// 記録の灯が前照灯の ModelBin の物か。
function headLampRecord(record) {
  const base = String(record?.source_modelbin || '').replace(/\\/g, '/').toLowerCase().split('/').pop() || '';
  return HEAD_LAMP_ENTRY.test(base);
}

// 記録の灯が、回転灯の色付きのガラスか。
const LIGHTBAR_ENTRY = /(^|\/)lightbar_[^/]*\.modelbin$/;
function lightbarGlassRecord(record) {
  return (record?.surface === 'glass' || record?.material_class === 'glass')
    && LIGHTBAR_ENTRY.test(String(record?.source_modelbin || '').replace(/\\/g, '/').toLowerCase());
}

// 点ける灯のきっかけの強さ（点けないなら null）。前照灯の代わりのきっかけは、前照灯の ModelBin の物だけ。
function litTriggerLevel(record, trigger) {
  if (LAMP_LOOK.lightbarTriggers.includes(trigger)) {
    return lightbarGlassRecord(record) ? LAMP_LOOK.lightbarGlass : null;
  }
  if (LIT_LAMP_TRIGGERS.has(trigger)) return LIT_LAMP_TRIGGERS.get(trigger);
  if (headLampRecord(record) && headFallbackTrigger(renderContract?.body_trim_colors) === trigger) {
    return LAMP_LOOK.headFallbackIntensity;
  }
  return null;
}

// 展示の場面で点いている灯の発光：{hex（sRGB の #rrggbb）, intensity} か null。
// 原本の強さは灯ごとに 0.0001〜131072 と幅があるので、1 以上は同じ明るさにし、1 未満（弱い灯）は平方根で弱める。
function lampEmission(record) {
  const trigger = Number(record?.emission_trigger);
  const level = Number.isInteger(trigger) ? litTriggerLevel(record, trigger) : null;
  if (level === null) return null;
  const hex = String(record.emission_rgba_hex || '');
  if (!/^#[0-9a-f]{8}$/i.test(hex) || /^#000000/i.test(hex)) return null;
  const raw = Number(record.emission_intensity);
  // 原本の強さが 1 以上は同じ明るさ、1 未満は平方根で弱める。前照灯は、原本の強さが基準より強ければ、基準に対する
  // 比で強める（上限 headStrengthMax 倍）
  const base = Number.isFinite(raw) ? Math.min(1, Math.sqrt(Math.max(0, raw))) : 1;
  const head = trigger !== 69 && trigger !== 32;
  const strength = head && Number.isFinite(raw)
    ? Math.max(base, Math.min(LAMP_LOOK.headStrengthMax, Math.max(0, raw) / LAMP_LOOK.headReferenceIntensity)) : base;
  const intensity = Number((level * strength).toFixed(3));
  return intensity >= 0.02 ? {hex: hex.slice(0, 7).toLowerCase(), intensity} : null;
}

// レンズが覆う割合（原本の Opacity_floatVal。0〜0.9）。値が無ければ原本のガラスの既定（0.005）に近い小さい値。
function lampLensCoverage(record) {
  const value = Number(record?.glass_opacity);
  if (Number.isFinite(value) && value >= 0) return Math.min(0.9, value);
  return record?.glass_opacity_texture === true ? 0.25 : 0.02;
}

// 記録の ModelBin の置き場所（例 scene/exterior/secondarylights）。
function entryFolder(entry) {
  const path = String(entry || '').replace(/\\/g, '/').toLowerCase();
  return path.includes('/') ? path.slice(0, path.lastIndexOf('/')) : '';
}

// 原本のランプのガラスの記録がある置き場所の一覧（車ごとに 1 回）。
const lampGlassFolderTables = new WeakMap();
function lampGlassFolders(proof) {
  if (!proof?.groups) return new Set();
  let folders = lampGlassFolderTables.get(proof);
  if (!folders) {
    folders = new Set();
    for (const record of Object.values(proof.groups)) {
      if (record?.surface !== 'glass' && record?.material_class !== 'glass') continue;
      const entry = String(record.source_modelbin || '').replace(/\\/g, '/').toLowerCase();
      const base = entry.split('/').pop() || '';
      if (LAMP_GLASS_ENTRY.test(base)) folders.add(entryFolder(entry));
    }
    lampGlassFolderTables.set(proof, folders);
  }
  return folders;
}
// ランプの部品の ModelBin の名前（ガラスの名前を除く）。
const LAMP_PART_ENTRY = /taillight|taillamp|chmsl|headlight|headlamp|foglight|sidemarker|indicator|turnsignal/;
// glass?HL＝ヘッドランプ、glass?TL＝テールランプ、glass?FL＝フォグランプ（NIS_SilviaKs_94 の glassLFL_a 等）。
const LAMP_GLASS_ENTRY = /taillight|taillamp|chmsl|headlight|headlamp|foglight|sidemarker|indicator|turnsignal|^lightbar_|glass[lrc]?(?:hl|tl|fl)[_.]/;

// 灯のいちばん外側のガラスの ModelBin（glassRTL・glassLHL・glassBumperFSideMarkers 等。灯の中のレンズ・電球のガラスは
// taillightR・headlightRBulbs 等の中にある）。原点が同じ部品どうしは奥行きの順に並ばないので、中のガラスを外側より先に
// 描く（2026-12-24。Car 368 の右の尾灯は中のレンズが後から描かれ、映り込みに外側の赤が掛からず、白い横線・網目に見えた）
const LAMP_OUTER_GLASS_ENTRY = /^glass/;
const LAMP_INNER_LENS_RENDER_ORDER = -0.5;
// 同じ部品（ModelBin）の中でも、内側のレンズを外側より先に描く（lamp-lens-layers.mjs）。外側から 1 層入るごとに下げる幅と、
// 層の上限（中の部品 −0.5 と外側のガラス 0 の間に収める）
const LAMP_LENS_LAYER_STEP = 0.05;
const LAMP_LENS_LAYER_MAX = 8;

// 点いている灯の発光部の、車の中の箱の一覧（組を作る前に 1 回）。色付きのレンズを光らせるかを決めるのに使う。
function litLampBoxesFor(root) {
  const proof = renderContract?.body_trim_colors;
  const boxes = [];
  if (proof?.schema !== 'lo4fh6.body-trim-original-color.v1' || !proof.groups) return boxes;
  root.updateMatrixWorld(true);
  root.traverse(child => {
    if (!child.isMesh || !child.geometry) return;
    const sha = String(child.userData?.lo4fh6_original_material_sha256
      || child.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
    const record = /^[0-9a-f]{64}$/.test(sha) ? proof.groups[sha] : null;
    const lit = record ? lampEmission(record) : null;
    if (!lit) return;
    if (!child.geometry.boundingBox) child.geometry.computeBoundingBox();
    const box = child.geometry.boundingBox.clone().applyMatrix4(child.matrixWorld);
    box.lo4LampEmission = lit;
    boxes.push(box);
  });
  return boxes;
}

// 色付きのレンズの奥に点いている灯があれば、レンズの光り {hex, intensity}。無色のレンズは光らせない
// （奥の灯がそのまま見える）。奥＝レンズの箱と灯の箱が重なり、重なりが灯の箱の 3 割以上。
function lampLensGlow(mesh, tintHex, litLampBoxes) {
  if (!litLampBoxes?.length || !mesh?.geometry) return null;
  const rgb = [1, 3, 5].map(i => Number.parseInt(tintHex.slice(i, i + 2), 16) / 255);
  const peak = Math.max(...rgb);
  // 無色のレンズ（2026-12-10）。前は光らせなかった
  const clear = !(peak > 0) || peak - Math.min(...rgb) <= 0.2;
  if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
  mesh.updateWorldMatrix(true, false);
  const lens = mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld);
  const size = new THREE.Vector3();
  const covered = litLampBoxes.some(box => {
    const overlap = box.clone().intersect(lens);
    if (overlap.isEmpty()) return false;
    const volume = b => { b.getSize(size); return Math.max(size.x, 1e-4) * Math.max(size.y, 1e-4) * Math.max(size.z, 1e-4); };
    return volume(overlap) >= 0.3 * volume(box);
  });
  if (!covered) return null;
  if (clear) return {hex: carHeadLightHex(), intensity: LAMP_LOOK.clearLensGlow, clear: true};
  const hex = '#' + rgb.map(v => Math.round(v / peak * 255).toString(16).padStart(2, '0')).join('');
  return {hex, intensity: LAMP_LOOK.lensGlow};
}

// その車の前照灯の光の色（sRGB の #rrggbb）。目録の car_lights の前照灯の灯（強い順の先頭）の色。無ければ白
function carHeadLightHex() {
  const rows = renderContract?.car_lights?.lights;
  const head = Array.isArray(rows) ? rows.find(row => Array.isArray(row?.parts) && row.parts.includes('head')
    && Array.isArray(row.color) && row.color.length === 3) : null;
  if (!head) return '#ffffff';
  const color = new THREE.Color().setRGB(...head.color.map(v => Math.max(0, Number(v) || 0)), THREE.LinearSRGBColorSpace);
  return '#' + color.getHexString(THREE.SRGBColorSpace);
}

// プロジェクターのレンズ（原本の car_lens）の光り {hex, intensity, projector} か null。レンズの箱を LAMP_LOOK.projectorReach
// 広げた中に、点いている発光部の箱の中心があれば、その発光部の色で光らせる。FER_488Pista_19 の前照灯は、発光部
// （light_hb_mask の円盤）がプロジェクターのレンズのすぐ奥（2 mm）にあり、レンズを不透明な面で描くと点いて見えなかった
// （ゲームのレンズはガラスで、奥の光が通って光る）。
function lampProjectorGlow(mesh, litLampBoxes) {
  if (!litLampBoxes?.length || !mesh?.geometry) return null;
  if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
  mesh.updateWorldMatrix(true, false);
  const reach = mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld).expandByScalar(LAMP_LOOK.projectorReach);
  const center = new THREE.Vector3();
  let best = null;
  for (const box of litLampBoxes) {
    const lit = box.lo4LampEmission;
    if (!lit || !reach.containsPoint(box.getCenter(center))) continue;
    if (!best || lit.intensity > best.intensity) best = lit;
  }
  if (!best) return null;
  return {hex: best.hex, intensity: Number((LAMP_LOOK.projectorGlow * Math.min(1, best.intensity)).toFixed(3)),
    projector: true};
}

// ランプの画像（記録の normal_texture・emission_texture：file・uv_channel・repeat）の見え方。読めていない・UV が無い
// 部品は null。intensity は法線の強さ（原本の値 × LAMP_LOOK.lensNormalScale）。
function lampTextureInfo(mesh, info, normalScale = LAMP_LOOK.lensNormalScale) {
  const file = String(info?.file || '');
  const texture = file ? sourceBodyTrimTextures.get(file) : null;
  const channel = Number(info?.uv_channel);
  if (!texture || ![0, 1].includes(channel) || !mesh?.geometry?.getAttribute(channel === 0 ? 'uv' : 'uv1')) return null;
  const repeat = Array.isArray(info.repeat) && info.repeat.length >= 2 && info.repeat.every(v => Number(v) > 0)
    ? [Number(info.repeat[0]), Number(info.repeat[1])] : [1, 1];
  const strength = Number(info.intensity);
  // 画像の向き（原本の UV_Orientation_floatVal。car_standard 系の画像すべて。2026-11-29）
  const rotation = partTextureRotation(info);
  return {file, texture, channel, repeat, key: `${file}:${channel}:${repeat.join('x')}${rotation ? ':r' + rotation : ''}`,
    intensity: Number.isFinite(strength) ? Number((strength * normalScale).toFixed(3)) : 1,
    ...(rotation ? {rotation} : {})};
}

// 部品の画像の記録の向き（rotation_degrees。度）をラジアンにする（無い・0 なら 0）。カーボンの織り目と同じ向きの取り方。
function partTextureRotation(info) {
  const degrees = Number(info?.rotation_degrees);
  return Number.isFinite(degrees) && degrees ? Number((degrees * Math.PI / 180).toFixed(6)) : 0;
}

// 部品の凹凸の法線の強さ（原本の Normal_Intensity_floatVal に掛ける倍率）。
const PART_NORMAL_SCALE = 1.0;

// ランプ・部品の画像の見え方（UV の番号・繰り返しごとに 1 つ。画像の実体は共有）。
const lampTextureViews = new Map();
function lampTextureView(info) {
  let view = lampTextureViews.get(info.key);
  if (!view) {
    view = trackTexture(info.texture.clone());
    view.channel = info.channel;
    view.wrapS = THREE.RepeatWrapping;
    view.wrapT = THREE.RepeatWrapping;
    view.repeat.set(info.repeat[0], info.repeat[1]);
    // カーボンの織り目の法線の向き（キー info.key に入っている。2026-11-27）
    if (Number.isFinite(Number(info.rotation))) view.rotation = Number(info.rotation);
    view.needsUpdate = true;
    lampTextureViews.set(info.key, view);
  }
  return view;
}

// ---- ライトの入・切（2026-11-23） ----
// 画面の「ライト」で、点いている灯の発光（発光部の材質の発光の強さ・点いた灯と重なるレンズの光り）だけを入・切する。
// 材質の発光の強さ（uniform）を 0 にするだけなので、シェーダーは作り直さない（押した瞬間に変わる）。レンズの映り込み・
// 色は変えない。初めは入（FH6 のガレージと同じく、点いている灯を光らせる）。選んだ状態は Viewer の設定に保存し、次に
// 開いたときは /api/manifest の viewer_preferences.lights で受け取る（最初の 1 回だけ。段階の表示の次の段・同じ車の
// 差し替え・表示のリセットでは変えない）。6 方向の画像・画像の保存は、その時の状態で撮る。
let lampLightsOn = true;
let lampLightsPreferenceApplied = false;
const lampLightMaterials = new Set();
// 照明の色ごとの灯の明るさの倍率（場面の露出の代わりの gain と同じ。標準・昼・夕方は 1）
function lampLightBoost() {
  return lightColorLook()?.gain ?? 1;
}
// 灯の発光の倍率。無色のレンズの光り（emission.clear）は暗い時刻の量（lampGlowAmount）だけで光る（標準・昼・夕方は 0）
function lampMaterialBoost(material) {
  return material.userData.lo4LampClearLens ? lampGlowAmount() * headLampOpenFactor() : lampLightBoost();
}
function registerLampLight(material, emission) {
  if (!emission) return;
  material.userData.lo4LampLightIntensity = emission.intensity;
  if (emission.projector) material.userData.lo4LampProjectorGlow = true;
  if (emission.clear) material.userData.lo4LampClearLens = true;
  lampLightMaterials.add(material);
  material.addEventListener('dispose', () => lampLightMaterials.delete(material));
  material.emissiveIntensity = lampLightsOn ? emission.intensity * lampMaterialBoost(material) : 0;
}
function applyLampLights(on) {
  lampLightsOn = on !== false;
  for (const material of lampLightMaterials) {
    material.emissiveIntensity = lampLightsOn ? material.userData.lo4LampLightIntensity * lampMaterialBoost(material) : 0;
  }
  lightsButton?.setAttribute('aria-pressed', String(lampLightsOn));
  return lampLightsOn;
}
function toggleLampLights() {
  const on = applyLampLights(!lampLightsOn);
  // 次に開いたときも同じ状態にするよう、Viewer の設定に保存する（ブラウザーで開いたときは保存しない）
  try {
    const api = window.pywebview?.api;
    if (api?.save_viewer_lights) void Promise.resolve(api.save_viewer_lights(on)).catch(() => false);
  } catch (_error) {
    // 保存できなくても、この窓の灯は変わる
  }
  requestRender();
  viewerEvent('lights', '', {on, materials: lampLightMaterials.size});
}

// ---- 照明の選択肢の「Xbox」の覚え方（2026-11-28） ----
// 「照明」の選択肢で Xbox と Horizon Home ソフトを行き来すると、照明の組（SCENE_LIGHTING_LOOKS）がその場で変わる
// （changeEnvironmentMode。ページは開き直さない。露出・背景・床・光は値を変えるだけ、映り込みの部屋（PMREM）は作り直す。
// シェーダーは作り直さない）。選んだ組は Viewer の設定（viewer_lighting）に保存し、次に開いたときは /api/manifest の
// viewer_preferences.lighting で受け取る（最初の 1 回だけ。URL で照明を指定したときは URL を使う）。
function saveSceneLighting(name) {
  // 次に開いたときも同じ組にするよう、Viewer の設定に保存する（ブラウザーで開いたときは保存しない）
  try {
    const api = window.pywebview?.api;
    if (api?.save_viewer_lighting) void Promise.resolve(api.save_viewer_lighting(name)).catch(() => false);
  } catch (_error) {
    // 保存できなくても、この窓の照明は変わる
  }
}
// 保存する照明の名前（ゲーム風＝standard・Xbox風＝xbox・スタジオ風＝studio）と、選択肢の値の対応（2026-11-28 に
// スタジオ風を足した。以前はスタジオ風を選んでも保存されず、次に開くとゲーム風に戻っていた）。研究・診断用の照明は保存しない。
// 2026-12-23 にスタジオ（ゲーム）＝showroom を足した
const SAVED_LIGHTING_CHOICES = Object.freeze({standard: 'home_soft', xbox: 'xbox', studio: 'studio', garage: 'garage',
  showroom: 'showroom'});
function savedLightingName(choice) {
  return Object.keys(SAVED_LIGHTING_CHOICES).find(name => SAVED_LIGHTING_CHOICES[name] === choice) || null;
}
function applySavedSceneLighting(name) {
  const choice = SAVED_LIGHTING_CHOICES[name];
  if (!choice || choice === environmentChoice() || environmentMode !== 'home_soft') return;
  environmentMode = SCENE_LIGHTING_CHOICES.includes(choice) ? 'home_soft' : choice;
  sceneLighting = SCENE_LIGHTING_CHOICES.includes(choice) ? choice : 'standard';
  if (!reflectionStrengthExplicit) {
    reflectionStrength = defaultReflectionStrengthForEnvironment(environmentMode);
    applyReflectionStrength();
  }
  environmentModeSelect.value = environmentChoice();
  applyEnvironmentPresentation();
  applyLightProfile(materialMode);
  updateCompareControls();
  rebuildStudioEnvironment();
}

// ---- 画面の設定の保存（言語・自動回転の入・切・デモ用保護。2026-11-28） ----
// ページで選んだ値を Viewer の設定に保存し、次に開いたとき（同じ窓で次の車・窓の開き直し・Viewer の起動し直し）は
// /api/manifest の viewer_preferences で受け取る（最初の 1 回だけ。段階の表示の次の段・同じ車の差し替えでは変えない）。
// ブラウザーで開いたとき（撮影の道具）は保存の口が無く、Python も渡さないので既定のまま。
function saveViewerDisplaySetting(name, value) {
  try {
    const api = window.pywebview?.api;
    if (api?.save_viewer_display_setting) {
      void Promise.resolve(api.save_viewer_display_setting(name, value)).catch(() => false);
    }
  } catch (_error) {
    // 保存できなくても、この窓の表示は変わる
  }
}
// ---- 「HDR の見え方に寄せる」の入・切（2026-11-29） ----
// 照明の欄のチェック（#hdr-look）。入なら、どの照明でも ACES の後に表示の色域の行列を掛ける（lo4XboxDisplayGamut）。
// 材質のシェーダーは作り直さず、共有する露出の符号を変えるだけ（材質の直描き・輪郭補正の合成・デモ用保護の合成の 3 つ）。
// 選んだ状態は Viewer の設定（viewer_hdr_look）に保存する。照明を切り替えても入・切は変えない。
function applyHdrDisplayLook(on) {
  hdrDisplayLook = xboxDisplayGamutInstalled && on === true;
  if (hdrLookCheckbox) {
    hdrLookCheckbox.checked = hdrDisplayLook;
    hdrLookCheckbox.disabled = !xboxDisplayGamutInstalled;
  }
  renderer.toneMappingExposure = lo4ToneMappingExposureFor(renderer.toneMappingExposure);
  if (presentationCompositeMaterial) {
    presentationCompositeMaterial.uniforms.lo4Exposure.value = renderer.toneMappingExposure;
  }
  requestRender();
  return hdrDisplayLook;
}
function changeHdrDisplayLook() {
  const on = applyHdrDisplayLook(hdrLookCheckbox.checked);
  saveViewerDisplaySetting('hdr_look', on);
  viewerEvent('hdr-look', '', {on, exposure: renderer.toneMappingExposure});
}

// ---- 照明の色の切り替え（2026-12-09） ----
// 照明の欄の「照明の色」（#light-color）。その場で光の色・背景・ガレージの見える部屋の色を変え、映り込みの部屋（PMREM）を
// 作り直す（材質のシェーダーは作り直さない。照明の組を替えるときと同じ重さ）。選んだ値は Viewer の設定（viewer_light_color）に
// 保存する。並べて比べる窓では照明の欄を出さない（「車体・部品」だけ）ので、両側とも保存した色で開き、窓の中では替えない。
function applyLightColor(name) {
  const next = LIGHT_COLOR_NAMES.includes(name) ? name : 'standard';
  if (lightColorSelect) lightColorSelect.value = next;
  if (next === lightColor) return false;
  lightColor = next;
  applyEnvironmentPresentation();
  applyLightProfile(materialMode);
  applyLampLights(lampLightsOn);  // 灯の発光の倍率（lampLightBoost）。床へ落とす光・光の輪は描くたびに読む
  rebuildStudioEnvironment();
  return true;
}
function changeLightColor() {
  const started = performance.now();
  applyLightColor(lightColorSelect.value);
  saveViewerDisplaySetting('light_color', lightColor);
  viewerEvent('light-color', '', {lightColor, exposure: renderer.toneMappingExposure,
    applyMs: Number((performance.now() - started).toFixed(2))});
}

let displayPreferencesApplied = false;
function applyViewerDisplayPreferences(preferences) {
  const prefs = preferences && typeof preferences === 'object' ? preferences : {};
  if (['ja', 'en'].includes(prefs.language) && prefs.language !== getLanguage()) {
    languageSelect.value = prefs.language;
    applyLanguage();
  }
  if (typeof prefs.demo_hide_title === 'boolean') demoHideTitle.checked = prefs.demo_hide_title;
  if (typeof prefs.demo_hide_source === 'boolean') demoHideSource.checked = prefs.demo_hide_source;
  if ([12, 24, 40].includes(prefs.demo_mosaic_strength)) {
    demoMosaicStrength.value = String(prefs.demo_mosaic_strength);
  }
  if (typeof prefs.demo_mosaic === 'boolean' && prefs.demo_mosaic !== demoMosaicBody.checked) {
    demoMosaicBody.checked = prefs.demo_mosaic;
    applyDemoMosaicPrivacy();
  }
  // URL の hdr-look（試しの上書き）があるときは、保存した値を使わない
  if (typeof prefs.hdr_look === 'boolean' && hdrLookUrlParam === null) applyHdrDisplayLook(prefs.hdr_look);
  // 照明の色（2026-12-09）。URL の light-color（試しの上書き）があるときは、保存した値を使わない
  if (LIGHT_COLOR_NAMES.includes(prefs.light_color) && lightColorUrlParam === null) applyLightColor(prefs.light_color);
  // 車体への映り込み（2026-12-24）。URL の car-reflection（試しの上書き）があるときは、保存した値を使わない
  if (typeof prefs.car_reflection === 'boolean' && carReflectionUrlParam === null) applyCarReflection(prefs.car_reflection);
  // ガレージの壁を表示（2026-12-07）。URL の garage-walls（試しの上書き）があるときは、保存した値を使わない
  // 床に車を映す（2026-12-23）。URL の floor-mirror（試しの上書き）があるときは、保存した値を使わない
  if (studioFloorMirrorModeOf(prefs.studio_floor_mirror) && studioFloorMirrorUrlParam === null) {
    applyStudioFloorMirror(prefs.studio_floor_mirror);
  }
  if (typeof prefs.garage_walls === 'boolean' && garageWallsUrlParam === null && prefs.garage_walls !== garageWallsOn) {
    garageWallsOn = prefs.garage_walls;
    applyGarageWalls();
  }
  slideshowControls.setSeconds(prefs.slideshow_seconds);
  if (prefs.auto_rotate === true && !controls.autoRotate && !sideBySide) {
    controls.autoRotate = true;
    rotateButton.setAttribute('aria-pressed', 'true');
    clearCameraViewSelection();
  }
}

// ランプのレンズの材質の値。色＝覆う割合の分の色（ガラスの色）、とても滑らか、深度は書かない。溝の法線があれば貼る。
function lampLensMaterialOptions(lens) {
  const emission = lens.glow || lens.emission;
  return {color: lens.tint, roughness: LAMP_LOOK.lensRoughness, metalness: 0.0, transparent: true,
    // 外側の滑らかな面（three.js の上塗り。法線の画像を当てない・F0 0.04）
    clearcoat: 1.0, clearcoatRoughness: LAMP_LOOK.lensRoughness,
    opacity: lens.coverage, depthWrite: false,
    ...(emission ? {emissive: emission.hex, emissiveIntensity: emission.intensity} : {}),
    ...(lens.normal ? {normalMap: lampTextureView(lens.normal),
      normalScale: new THREE.Vector2(lens.normal.intensity, lens.normal.intensity)} : {})};
}

// ランプのレンズ：奥（先に描いた不透明な部品）の色にレンズの色を掛け、映り込み（鏡面）と覆う割合の分の色・発光を
// 足す（色の付いた透明）。透過（transmission）は使わない（別の描画先へ不透明な部品をもう 1 回描く段が増える）。
// 合成：結果＝出す色 × 1 ＋ 奥 × 定数色（レンズの色 ×（1 − 覆う割合））。定数色は描画先の色の形で変える
// （画面は sRGB に写した後の色、線形の描画先は線形の色）。普通の半透明で描くと、映り込みも不透明度で薄くなり、
// 不透明度の小さい原本のレンズ（0.0005〜0.15）は映り込みが見えなかった。シェーダーは 1 種類だけ足す。
// 映り込み（2026-12-24）：原本のガラスのシェーダーは 2 層で映す。
//   外側の面：形の法線（溝を当てない）で映し、反射の強さは F0 0.04 のフレネル。強さの倍率は無い
//   内側の面（car_glass_detailed だけ）：溝の法線（BackNormal）で映し、(1 − 外側の反射) × ガラスの色 を掛ける
//   奥：ガラスの色 ×（1 − 外側の反射）×（1 − 内側の反射）
// 外側は three.js の上塗り（clearcoat）、内側は元の面で描く。奥に掛ける反射の分は、合成の定数色では画素ごとに変えられない
// ので、奥の明るさの見積もり（LAMP_LOOK.lensBackdrop）から足す量を減らす形で入れる。
const LAMP_LENS_LAYERS_GLSL = `
  // ランプのレンズ：外側の面と内側の溝の面の映り込み（奥の色は合成で掛ける）
  vec3 lo4LensOuter = 1.0 - Fcc;
  vec3 lo4LensInner = 1.0 - lo4LensBack * F_Schlick( vec3( 0.04 ), 1.0, saturate( dot( normal, geometryViewDir ) ) );
  vec3 lo4LensSpecular = clearcoatSpecularDirect + clearcoatSpecularIndirect
    + lo4LensOuter * lo4LensTint * totalSpecular * lo4LensBack;
${carReflectionInstalled ? '  lo4LensSpecular *= lo4CarReflection.x;  // 車体への映り込みが切のときは映さない' : ''}
  gl_FragColor = vec4( totalDiffuse * diffuseColor.a + totalEmissiveRadiance, 1.0 );
#ifndef TONE_MAPPING
  gl_FragColor.rgb += lo4LensSpecular;
#endif
`;
const LAMP_LENS_OUTPUT_GLSL = `#include <colorspace_fragment>
#ifdef TONE_MAPPING
  // 画面の色で足すので、奥の見積もりに線形の光で足した結果との差だけを足す
  vec3 lo4LensSeen = lo4LensBehind * lo4LensOuter * lo4LensInner + toneMapping( lo4LensSpecular );
  gl_FragColor.rgb += max( sRGBTransferOETF( vec4( lo4LensSeen, 1.0 ) ).rgb
    - sRGBTransferOETF( vec4( vec3( lo4LensBehind ), 1.0 ) ).rgb, vec3( 0.0 ) );
#endif
`;
// レンズの奥の明るさの見積もり（線形）。display＝奥に掛けるレンズの色（画面の sRGB の値）
function lampLensBehind(display) {
  const seen = display.clone().multiplyScalar(LAMP_LOOK.lensBackdrop).convertSRGBToLinear();
  return 0.2126 * seen.r + 0.7152 * seen.g + 0.0722 * seen.b;
}
function installLampLensFilter(material, lens) {
  const linear = new THREE.Color(lens.tint).multiplyScalar(1 - lens.coverage);
  const display = linear.clone().convertLinearToSRGB();
  material.blending = THREE.CustomBlending;
  material.blendEquation = THREE.AddEquation;
  material.blendSrc = THREE.OneFactor;
  material.blendDst = THREE.ConstantColorFactor;
  material.blendEquationAlpha = THREE.AddEquation;
  material.blendSrcAlpha = THREE.ZeroFactor;
  material.blendDstAlpha = THREE.OneFactor;
  material.blendColor.copy(display);
  // 描く直前に、今の描画先（画面＝null、または描画先）に合わせて定数色を選ぶ（合成の設定はこの後に GPU へ渡る）
  material.onBeforeRender = drawer => {
    const output = drawer.getRenderTarget();
    const linearOutput = output !== null && output.texture?.colorSpace !== THREE.SRGBColorSpace;
    material.blendColor.copy(linearOutput ? linear : display);
  };
  material.onBeforeCompile = shader => {
    shader.uniforms.lo4LensTint = {value: new THREE.Color(lens.tint)};
    shader.uniforms.lo4LensBack = {value: lens.back ? 1 : 0};
    // 奥の見積もりの線形の明るさ（レンズの色を掛けた後）。色ごとに引くと、奥が見積もりより暗い灯（消えた尾灯）で
    // 映り込みが赤の補色（青緑）に寄ったので、明るさ 1 つにして映り込みの色を保つ
    shader.uniforms.lo4LensBehind = {value: lampLensBehind(display)};
    shader.fragmentShader = 'uniform vec3 lo4LensTint;\nuniform float lo4LensBack;\nuniform float lo4LensBehind;\n'
      + shader.fragmentShader.replace('#include <opaque_fragment>', LAMP_LENS_LAYERS_GLSL)
        .replace('#include <colorspace_fragment>', LAMP_LENS_OUTPUT_GLSL);
  };
  material.customProgramCacheKey = () => 'lo4-lamp-lens-filter-v2';
  material.userData.lo4LampLens = {tint: lens.tint, coverage: lens.coverage};
}

// 形を抜くための別の画像（データの側の alpha_texture：file・uv_channel・channel）。読めていなければ null。
// ラベル・バッジの文字は、ベースカラーと別の画像（不透明度の画像等）で抜かれているものがある（Car 4055 の
// Starlet のドアの文字のバッジは、抜かずに描くと灰色の長方形になっていた）。
function bodyTrimAlphaMask(record) {
  const info = record?.alpha_texture;
  const file = String(info?.file || '');
  const texture = file ? sourceBodyTrimTextures.get(file) : null;
  if (!texture) return null;
  const channel = ['r', 'g', 'b', 'a'].includes(info.channel) ? info.channel : 'a';
  const uvChannel = [0, 1].includes(Number(info.uv_channel)) ? Number(info.uv_channel) : 0;
  const repeat = Array.isArray(info.repeat) && info.repeat.length >= 2 && info.repeat.every(v => Number(v) > 0)
    ? [Number(info.repeat[0]), Number(info.repeat[1])] : [1, 1];
  return {file, texture, channel, uvChannel, repeat, rotation: partTextureRotation(info)};
}

// ナンバーの下の段の字（データの側の plate_characters。2026-11-29）。原本の字の板は、8 つの四角の UV0 がどれも
// 字の画像の升 (0, 0) を指し、TEXCOORD_3（three.js の uv3）の u×欄の数 が欄の番号（読む向きの左から）。ゲームは
// 欄ごとの升の番号で UV0 をずらして字を選ぶので、同じく UV0 を升の分だけずらす（空きの欄は形の無い角へ寄せる）。
// 形（geometry）ごとに 1 回だけ。ずらした UV0 は色・形・凹凸の画像が共有する。
function applyLicensePlateCharacters(mesh) {
  const geometry = mesh?.geometry;
  if (!geometry || geometry.userData?.lo4fh6PlateCharacters) return false;
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || geometry.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  const info = renderContract?.body_trim_colors?.groups?.[sha]?.plate_characters;
  if (!info) return false;
  const cells = Array.isArray(info.cells) ? info.cells.map(Number) : [];
  const grid = Array.isArray(info.grid) ? info.grid.map(Number) : [];
  const slotUv = geometry.getAttribute(`uv${Number(info.slot_uv_channel)}`);
  const uv = geometry.getAttribute('uv');
  if (!slotUv || !uv || !cells.length || grid.length !== 2 || !grid.every(v => v > 0)) return false;
  const blank = Array.isArray(info.blank_uv) ? info.blank_uv.map(Number) : [0, 0];
  const shifted = uv.clone();
  for (let i = 0; i < uv.count; i += 1) {
    const slot = Math.min(cells.length - 1, Math.max(0, Math.floor(slotUv.getX(i) * cells.length)));
    const cell = cells[slot];
    if (!(Number.isInteger(cell) && cell >= 0 && cell < grid[0] * grid[1])) {
      shifted.setXY(i, blank[0], blank[1]);
      continue;
    }
    shifted.setXY(i, uv.getX(i) + (cell % grid[0]) / grid[0], uv.getY(i) + Math.floor(cell / grid[0]) / grid[1]);
  }
  geometry.setAttribute('uv', shifted);
  geometry.userData.lo4fh6PlateCharacters = String(info.text || '');
  return true;
}

// 切り抜きの画像の繰り返しがこれより多い材質は、透明度を MSAA の覆う割合にする（installBodyTrimAlphaMask）。
const TILED_MASK_REPEAT = 2;

// 形を抜く画像の見え方（UV の番号ごと）と、読むチャンネルの差し替え（three.js の alphaMap は緑を読む）。
const bodyTrimAlphaMaskViews = new Map();
function installBodyTrimAlphaMask(material, mask) {
  const key = `${mask.file}:${mask.uvChannel}:${mask.repeat.join('x')}${mask.rotation ? ':r' + mask.rotation : ''}`;
  let view = bodyTrimAlphaMaskViews.get(key);
  if (!view) {
    view = trackTexture(mask.texture.clone());
    view.channel = mask.uvChannel;
    view.wrapS = THREE.RepeatWrapping;
    view.wrapT = THREE.RepeatWrapping;
    view.repeat.set(mask.repeat[0], mask.repeat[1]);
    if (mask.rotation) view.rotation = mask.rotation;
    view.needsUpdate = true;
    bodyTrimAlphaMaskViews.set(key, view);
  }
  material.alphaMap = view;
  if (!(material.alphaTest > 0) && !material.transparent) material.alphaTest = 0.5;
  // 繰り返しの多い網・ハニカムの切り抜き（2026-11-23）：遠くでは画像の細かい段（ミップ）で透明度が平均され、
  // しきい値 0.5 を下回って網が全部消えた（Car 4354 のドアの後ろの金網は網の太さが 3 割、20 回の繰り返し）。
  // 透明度を MSAA の覆う割合にして（alphaToCoverage）、遠くでは網の割合だけ見え、近くでは穴が抜けるようにする。
  if (Math.max(...mask.repeat) > TILED_MASK_REPEAT && !material.transparent) {
    material.alphaTest = 0;
    material.alphaToCoverage = true;
  }
  if (mask.channel !== 'g') {
    const previous = material.onBeforeCompile;
    material.onBeforeCompile = (shader, renderer) => {
      if (previous) previous(shader, renderer);
      shader.fragmentShader = shader.fragmentShader.replace('#include <alphamap_fragment>',
        `#ifdef USE_ALPHAMAP\n  diffuseColor.a *= texture2D( alphaMap, vAlphaMapUv ).${mask.channel};\n#endif`);
    };
    material.customProgramCacheKey = () => `lo4-alpha-mask-${mask.channel}`
      + (material.userData.lo4CarbonWeave ? '-carbon' : '');
  }
}

// 材質の種類ごとの金属度・粗さ・切り抜き。値が無ければ null（今までどおり）。
// - ランプの中のめっき・反射板（ヘッドライト等の部品で、材質名に chrome・reflector・metal 等）は、景色を映す金属
//   （金属 1.0・粗さ 0.06。中立の灰色の樹脂のままでは、ガラスの奥が白く濁って見えた）。
// - 色を解けない材質の既定値（family-default）は、データの側が決めた金属度・粗さ。
// - 切り抜き（alpha_mode = cutout）は alphaTest、半透明（blend）は透明の扱いで描く。
function bodyTrimSurfaceOverrides(record, profile, lampMaterial, entry = '') {
  const overrides = {};
  // 部品の名前がランプ（前の角の灯 bumperFSideMarkers 等）なら、役割が明るい金属・樹脂でも灯の中の部品として扱う
  // （2026-11-23。3960 の前の角の灯のめっきは明るい金属で描かれ、明るい橙に見えた。Xbox では暗い赤茶）。
  const lampPart = SOURCE_LAMP_PROFILES.has(profile)
    || LAMP_PART_ENTRY.test(String(entry || '').split('/').pop() || '');
  // 原本が発光部の材質（emitter）なら、GLB の材質名が chrome でも磨いた金属にしない（2026-11-23。Car 3960 の
  // フォグの奥は GLB の名前が Chrome_Smooth、原本は emitter（梨地の金属の画像）。鏡の金属にすると暗い景色を映して黒く、
  // Xbox の画像では白っぽい梨地に見える）。
  const lampMetal = lampPart && record?.emissive !== true
    && (/chrome|reflector|metal|alumin|silver/.test(lampMaterial) || record?.shader_family === 'car_reflector');
  // 灯の中の金属は、灯の殻とレンズに囲まれて景色の光が届きにくいので、色（金属では映り込みの強さ）を
  // LAMP_LOOK.innerReflectance 倍にする（lampInnerShade。sourceBodyTrimColor が色に掛け、材質へは渡さない）。
  // 反射器（car_reflector）は外を向いて見る人の側の光を返すので下げない（3960 の後ろの下の帯：Xbox で 242,0,0）。
  if (lampMetal) Object.assign(overrides, {metalness: 1.0, roughness: 0.06,
    ...(record?.shader_family === 'car_reflector' ? {} : {lampInnerShade: LAMP_LOOK.innerReflectance})});
  // 発光部の材質で、原本のベースカラーの画像が金属の面の画像（_fmnext/metalsurface。lamp/emitter の既定は梨地の
  // 金属 sandblasted）なら、梨地の金属で描く（灯の奥の反射板。白い樹脂で描くと、点いていない灯も白く光って見えた。
  // Xbox の画像の 3960 のフォグの奥は灰色の梨地）。
  if (record?.emissive === true && /metalsurface/i.test(String(record?.base_color_texture || '')))
    Object.assign(overrides, {metalness: 1.0, roughness: 0.45,
      // 点いた灯（lampEmission）だけ litInnerReflectance。代わりに点ける 15・70 は、点けない車では今までどおり
      lampInnerShade: (lampEmission(record) && LAMP_LOOK.litInnerReflectance.get(Number(record?.emission_trigger)))
        ?? LAMP_LOOK.innerReflectance});
  if (record?.color_origin === 'family-default') {
    if (Number.isFinite(Number(record.metalness))) overrides.metalness = boundedMaterialValue(record.metalness, 0.1);
    if (Number.isFinite(Number(record.roughness))) overrides.roughness = boundedMaterialValue(record.roughness, 0.6);
  }
  if (record?.alpha_mode === 'cutout') {
    const cutoff = Number(record.alpha_cutoff);
    overrides.alphaTest = Number.isFinite(cutoff) && cutoff > 0 && cutoff < 1 ? cutoff : 0.5;
  } else if (record?.alpha_mode === 'blend') {
    Object.assign(overrides, {transparent: true, depthWrite: false});
  }
  return Object.keys(overrides).length ? overrides : null;
}

// カーボンの織り目（データの側の carbon_weave：mask＝{file・uv_channel・repeat}、tint_a_rgba_hex・tint_b_rgba_hex）。
// 画像が読めていなければ null。
function carbonWeaveInfo(record) {
  const weave = record?.carbon_weave;
  const mask = weave?.mask || {};
  const file = String(mask.file || '');
  const texture = file ? sourceBodyTrimTextures.get(file) : null;
  const tintA = String(weave?.tint_a_rgba_hex || '');
  const tintB = String(weave?.tint_b_rgba_hex || '');
  if (!texture || !/^#[0-9a-f]{6,8}$/i.test(tintA) || !/^#[0-9a-f]{6,8}$/i.test(tintB)) return null;
  const channel = [0, 1].includes(Number(mask.uv_channel)) ? Number(mask.uv_channel) : 1;
  const repeat = Array.isArray(mask.repeat) && mask.repeat.length >= 2 && mask.repeat.every(v => Number(v) > 0)
    ? [Number(mask.repeat[0]), Number(mask.repeat[1])] : [50, 50];
  // 織り目の向き（原本の UV_Orientation_floatVal。0・45・90・135 度等）。画像の UV を回す。
  const degrees = Number(weave.rotation_degrees);
  const rotation = Number.isFinite(degrees) ? Number((degrees * Math.PI / 180).toFixed(6)) : 0;
  // 織り目の法線（原本の WeaveNormal_Texture。2026-11-27）：マスクと同じ UV・繰り返し・向き。強さは
  // WeaveNormal_Intensity_floatVal。読めていなければ法線なし（今までどおり）。
  const normalFile = String(weave.normal?.file || '');
  const normalTexture = normalFile ? sourceBodyTrimTextures.get(normalFile) : null;
  const normalIntensity = Number(weave.normal_intensity);
  const normal = normalTexture ? {file: normalFile, texture: normalTexture, channel, repeat, rotation,
    key: `${normalFile}:${channel}:${repeat.join('x')}:r${rotation}`,
    intensity: Number.isFinite(normalIntensity) ? Math.max(0, Math.min(4, normalIntensity)) : 1} : null;
  const value = (raw, fallback) => (Number.isFinite(Number(raw)) ? Math.max(0, Math.min(1, Number(raw))) : fallback);
  return {file, texture, channel, tiling: repeat[0], repeat, rotation, tintA: tintA.slice(0, 7).toLowerCase(),
    tintB: tintB.slice(0, 7).toLowerCase(), normal,
    // 光り方（原本の Roughness・Metalness・AnisoStrength・ClearCoatCoverage・ClearCoatRoughness の値）
    surface: {roughness: value(weave.roughness, 0.35), metalness: value(weave.metalness, 0.2),
      anisotropy: value(weave.anisotropy, 0), clearcoat: value(weave.clearcoat, 0),
      clearcoatRoughness: value(weave.clearcoat_roughness, 0)}};
}

// カーボンの材質：マスク（画像の赤）で 2 色を混ぜる。シェーダーは 1 種類だけ足す（キャッシュのキーを固定）。
// 糸の向き（2026-11-27）：マスクの白い所は縦糸、黒い所は横糸（原本の織り目の法線の筋と同じ）。光り方の向き
// （anisotropy）をマスクで 90 度回し、升ごとに光る向きが変わる（ゲームの、升ごとに明るさの違う市松の模様）。
function installCarbonWeave(material, carbon) {
  const tintA = new THREE.Color(carbon.tintA);
  const tintB = new THREE.Color(carbon.tintB);
  material.onBeforeCompile = shader => {
    shader.uniforms.lo4CarbonTintA = {value: tintA};
    shader.uniforms.lo4CarbonTintB = {value: tintB};
    shader.fragmentShader = 'uniform vec3 lo4CarbonTintA;\nuniform vec3 lo4CarbonTintB;\nfloat lo4WeaveMask = 0.0;\n'
      + shader.fragmentShader.replace('#include <map_fragment>',
        '#ifdef USE_MAP\n  vec4 lo4Weave = texture2D( map, vMapUv );\n  lo4WeaveMask = lo4Weave.r;\n'
        + '  diffuseColor.rgb = mix( lo4CarbonTintA, lo4CarbonTintB, lo4Weave.r );\n#endif')
        .replace('#include <lights_physical_fragment>', THREE.ShaderChunk.lights_physical_fragment.replace(
          'vec2 anisotropyV = anisotropyVector;',
          'vec2 anisotropyV = mix( anisotropyVector, vec2( - anisotropyVector.y, anisotropyVector.x ), step( 0.5, lo4WeaveMask ) );'));
  };
  material.userData.lo4CarbonWeave = true;
  material.customProgramCacheKey = () => 'lo4-carbon-weave-v2';
}

// body_trim_colors の原本ベースカラーTextureを先に読み込む（材質の作成は同期のため）。
// 読み込めないTextureは平均色のまま描き、件数を報告する（黙って省略しない）。
const sourceBodyTrimTextures = new Map();
let sourceBodyTrimTextureFailures = 0;
// ゲームの BC7（1×1 までの全段のミップ付き）のまま渡す飾りの画像（2026-11-20、FH6 に近づける案 ①）。
// 形：LO4BC7 の印と版（8 バイト）・幅・高さ（各 4 バイト）・全段の画素。PNG にした画像と一番上の段の画素は同じ
// （BC7 の復号は規格どおり。透明の部分が無い画像だけ）。ミップはゲームのもの。BC7 を受け取れない GPU では、
// サーバーに PNG を頼む（?png=1）。
const BC7_TEXTURE_MAGIC = [76, 79, 52, 66, 67, 55, 0, 1];
// 4×4 の塊の形（BC7 は 16 バイト、BC4 は 8 バイト）の、1×1 までの全段
function compressedMipLevels(bytes, width, height, blockBytes) {
  const mipmaps = [];
  let offset = 0, w = width, h = height;
  for (;;) {
    const size = Math.max(1, Math.ceil(w / 4)) * Math.max(1, Math.ceil(h / 4)) * blockBytes;
    if (offset + size > bytes.byteLength) throw new Error('Compressed texture data is truncated.');
    mipmaps.push({data: bytes.subarray(offset, offset + size), width: w, height: h});
    offset += size;
    if (w === 1 && h === 1) break;
    w = Math.max(1, w >> 1);
    h = Math.max(1, h >> 1);
  }
  if (offset !== bytes.byteLength) throw new Error('Compressed texture data has extra bytes.');
  return mipmaps;
}

function bc7MipLevels(bytes, width, height) {
  return compressedMipLevels(bytes, width, height, 16);
}

async function loadBodyTrimBc7Texture(url) {
  if (!renderer.extensions.has('EXT_texture_compression_bptc')) return loadTexture(`${url}?png=1`, true);
  const buffer = await fetchTextureBytes(url);
  const bytes = new Uint8Array(buffer);
  if (bytes.byteLength < 16 || BC7_TEXTURE_MAGIC.some((value, index) => bytes[index] !== value)) {
    throw new Error('BC7 texture header is invalid.');
  }
  const header = new DataView(buffer, 8, 8);
  const width = header.getUint32(0, true);
  const height = header.getUint32(4, true);
  if (!width || !height || Math.max(width, height) > renderer.capabilities.maxTextureSize) {
    throw new Error('BC7 texture size is invalid.');
  }
  const mipmaps = bc7MipLevels(bytes.subarray(16), width, height);
  const texture = trackTexture(new THREE.CompressedTexture(mipmaps, width, height, THREE.RGBA_BPTC_Format));
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.flipY = false;
  texture.generateMipmaps = false;
  texture.wrapS = THREE.ClampToEdgeWrapping;
  texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.anisotropy = qualityProfile().anisotropy;
  texture.needsUpdate = true;
  return texture;
}

// ラベルの記号（色の画像と透明度の画像）は、元の 2 枚をゲームの形のまま受け取り、GPU で 1 回だけ合わせる
// （2026-11-21、FH6 に近づける案 ① の続き。以前は Python が合わせた PNG を書いていた）。合わせ方は PNG と同じ：
// 色は上書きの色（sRGB の 8 ビット）か色の画像の色、透明度は色の画像の α × 透明度の画像の 1 チャンネル目。
// 出来上がりは PNG と同じく sRGB の 8 ビットの RGBA の画像（ミップは GPU で作る）。BC7・BC4 を受け取れない GPU や、
// 合わせるのに失敗したときは、サーバーに合わせた PNG を頼む（?png=1）。
// 受け取る形：LO4TEX の印と版（8 バイト）・形（1＝BC7、2＝BC4、3＝RGBA8、4＝BC5、5＝BC1、6＝BC3、7＝R8、8＝符号つきの BC4）・
// 幅・高さ（各 4 バイト）・画素。
const LABEL_TEXTURE_MAGIC = [76, 79, 52, 84, 69, 88, 0, 1];
// 2026-11-29：5＝BC1（ゲームの形式の番号 0。以前は BC4 と取り違えていた）・6＝BC3・7＝R8（非圧縮の 1 チャンネル）・
// 8＝符号つきの BC4 を足した。
const LABEL_PART_FORMATS = {1: {name: 'bc7', block: 16}, 2: {name: 'bc4', block: 8}, 3: {name: 'rgba8', block: 0},
  4: {name: 'bc5', block: 16}, 5: {name: 'bc1', block: 8}, 6: {name: 'bc3', block: 16}, 7: {name: 'r8', block: 0},
  8: {name: 'bc4s', block: 8}};
const COMPRESSED_PART_FORMATS = {bc7: THREE.RGBA_BPTC_Format, bc4: THREE.RED_RGTC1_Format, bc5: THREE.RED_GREEN_RGTC2_Format,
  bc1: THREE.RGBA_S3TC_DXT1_Format, bc3: THREE.RGBA_S3TC_DXT5_Format, bc4s: THREE.SIGNED_RED_RGTC1_Format};
// 形ごとに GPU が要る拡張（色の画像は sRGB のまま読むので、S3TC は sRGB の拡張も要る）。無い GPU では PNG を使う。
function partFormatSupported(name, color) {
  if (name === 'rgba8' || name === 'r8') return true;
  if (name === 'bc7') return renderer.extensions.has('EXT_texture_compression_bptc');
  if (name === 'bc4' || name === 'bc5' || name === 'bc4s') return renderer.extensions.has('EXT_texture_compression_rgtc');
  if (name === 'bc1' || name === 'bc3') {
    return renderer.extensions.has('WEBGL_compressed_texture_s3tc')
      && (!color || renderer.extensions.has('WEBGL_compressed_texture_s3tc_srgb'));
  }
  return false;
}

// ---- 部品の画像を 1 回の束で受け取る（api/local-render/texture-bundle。2026-11-23） ----
// 1 台でページはゲームの画像を約 250 回（swatch 112・飾りの bc7 47・ラベル 31 ×2）取りに来ていた。同じ時（同じ回の
// 処理の中）に頼まれた画像は集めて 1 回の束で受け取る。束の形：LO4BDL の印と版（8 バイト）・数（4 バイト）、項目ごとに
// 名前の長さ（2 バイト）・名前・中身の長さ（4 バイト）・中身（1 枚ごとの受け口と同じバイト列）。
// 束に無い物・束が受け取れない時（古いサーバーなど）は、今までどおり 1 枚ずつ取りに行く。
const TEXTURE_BUNDLE_MAGIC = [76, 79, 52, 66, 68, 76, 0, 1];
// 1 回の束に入れる数。1 台の約 250 枚を 24 枚ずつの束に分け、ブラウザーの同時接続（6 本）で並行に受け取る。
// 束が 1 つだと、全部が届くまで GPU の処理（BC の変換・ラベルの合わせ）を始められず、2 回目に開く車で遅くなった。
const TEXTURE_BUNDLE_MAX_ITEMS = 24;
// 同時に受け取る束の数の上限（2026-11-28 の 3 回目）。ブラウザーの同時接続 6 本を束で埋めると、車体の GLB・ペイントの
// 入力・覆いの画像がその後ろで待った（入れ替えで 0.1〜0.2 秒）。2 本は空けておく。待つ束は頼まれた順に送る。
const TEXTURE_BUNDLE_MAX_IN_FLIGHT = 4;
const textureBundleQueue = [];
const textureBundleWaiting = [];
let textureBundleInFlight = 0;
let textureBundleFlushScheduled = false;
let textureBundleSupported = true;

// 1 枚ごとの受け口の URL を、束の項目の名前にする（束で渡せない URL は null）
function textureBundleItemName(url) {
  const value = String(url || '');
  let match = /^\.\/api\/local-render\/swatch\/([0-9a-f]{64})$/.exec(value);
  if (match) return `swatch/${match[1]}`;
  match = /^\.\/api\/local-render\/body-trim-texture\/([0-9a-f]{64})\.bc7$/.exec(value);
  if (match) return `bc7/${match[1]}`;
  match = /^\.\/api\/local-render\/body-trim-texture\/([0-9a-f]{64})\.label\?part=(base|alpha)$/.exec(value);
  if (match) return `label/${match[1]}/${match[2]}`;
  return null;
}

async function fetchSingleTextureBytes(url) {
  const response = await fetch(url, {signal: loadAbort.signal});
  if (!response.ok) throw new Error(`Texture load failed (${response.status}).`);
  const buffer = await response.arrayBuffer();
  if (viewerDisposed) throw new Error('Viewer closed.');
  swatchTextureStats.single += 1;
  return buffer;
}

function parseTextureBundle(buffer) {
  const bytes = new Uint8Array(buffer);
  if (bytes.byteLength < 12 || TEXTURE_BUNDLE_MAGIC.some((value, index) => bytes[index] !== value)) {
    throw new Error('Texture bundle header is invalid.');
  }
  const view = new DataView(buffer);
  const count = view.getUint32(8, true);
  const entries = new Map();
  let offset = 12;
  for (let index = 0; index < count; index++) {
    if (offset + 2 > bytes.byteLength) throw new Error('Texture bundle is truncated.');
    const nameLength = view.getUint16(offset, true);
    offset += 2;
    const name = String.fromCharCode(...bytes.subarray(offset, offset + nameLength));
    offset += nameLength;
    if (offset + 4 > bytes.byteLength) throw new Error('Texture bundle is truncated.');
    const length = view.getUint32(offset, true);
    offset += 4;
    if (offset + length > bytes.byteLength) throw new Error('Texture bundle is truncated.');
    // 1 枚ごとの受け口と同じく、先頭から始まる入れ物にする（読み手は 8 バイト目などの位置を決め打ちで読む）
    entries.set(name, buffer.slice(offset, offset + length));
    offset += length;
  }
  return entries;
}

async function flushTextureBundleQueue() {
  textureBundleFlushScheduled = false;
  const batch = textureBundleQueue.splice(0, TEXTURE_BUNDLE_MAX_ITEMS);
  if (textureBundleQueue.length) scheduleTextureBundleFlush();
  if (!batch.length) return;
  if (textureBundleInFlight >= TEXTURE_BUNDLE_MAX_IN_FLIGHT) {
    await new Promise(resolve => textureBundleWaiting.push(resolve));
  }
  textureBundleInFlight += 1;
  let entries = null;
  try {
    const names = [...new Set(batch.map(item => item.name))];
    const response = await fetch(`./api/local-render/texture-bundle?items=${names.join(',')}`, {signal: loadAbort.signal});
    if (response.status === 404) textureBundleSupported = false;
    if (!response.ok) throw new Error(`Texture bundle load failed (${response.status}).`);
    entries = parseTextureBundle(await response.arrayBuffer());
    swatchTextureStats.bundles += 1;
  } catch (error) {
    if (!viewerDisposed) console.warn('部品の画像の束を受け取れませんでした。1 枚ずつ取りに行きます。', error);
    entries = null;
  } finally {
    textureBundleInFlight -= 1;
    textureBundleWaiting.shift()?.();
  }
  for (const item of batch) {
    const buffer = entries?.get(item.name);
    if (buffer) {
      swatchTextureStats.bundled += 1;
      item.resolve(buffer);
    } else {
      // 束に無い（渡せない）物は、1 枚ずつの道で同じ結果（成功・404）にする
      fetchSingleTextureBytes(item.url).then(item.resolve, item.reject);
    }
  }
}

function scheduleTextureBundleFlush() {
  if (textureBundleFlushScheduled) return;
  textureBundleFlushScheduled = true;
  // 同じ回の処理（GLTFLoader の材質の読み込み・飾りの画像の先読み）で頼まれた分を集めてから 1 回で取りに行く
  setTimeout(() => { flushTextureBundleQueue(); }, 0);
}

// 1 枚ごとの受け口の URL の中身（ArrayBuffer）。束で渡せる物は集めて束で受け取る。
function fetchTextureBytes(url) {
  const name = textureBundleSupported ? textureBundleItemName(url) : null;
  if (!name) return fetchSingleTextureBytes(url);
  return new Promise((resolve, reject) => {
    textureBundleQueue.push({url, name, resolve, reject});
    if (textureBundleQueue.length >= TEXTURE_BUNDLE_MAX_ITEMS) {
      textureBundleFlushScheduled = true;
      flushTextureBundleQueue();
    } else {
      scheduleTextureBundleFlush();
    }
  }).then(buffer => {
    if (viewerDisposed) throw new Error('Viewer closed.');
    return buffer;
  });
}

async function fetchBodyTrimLabelPart(url, color) {
  const buffer = await fetchTextureBytes(url);
  const bytes = new Uint8Array(buffer);
  if (bytes.byteLength < 20 || LABEL_TEXTURE_MAGIC.some((value, index) => bytes[index] !== value)) {
    throw new Error('Label texture header is invalid.');
  }
  const header = new DataView(buffer, 8, 12);
  const format = LABEL_PART_FORMATS[header.getUint32(0, true)];
  const width = header.getUint32(4, true);
  const height = header.getUint32(8, true);
  if (!format || !width || !height || Math.max(width, height) > renderer.capabilities.maxTextureSize) {
    throw new Error('Label texture size or format is invalid.');
  }
  // GPU が受け取れない形は失敗にする（呼んだ側がサーバーの PNG を使う）
  if (!partFormatSupported(format.name, color)) throw new Error(`Texture format ${format.name} is not supported by this GPU.`);
  const body = bytes.subarray(20);
  let texture;
  if (format.block) {
    texture = new THREE.CompressedTexture(compressedMipLevels(body, width, height, format.block), width, height,
      COMPRESSED_PART_FORMATS[format.name]);
    texture.minFilter = THREE.LinearMipmapLinearFilter;
  } else if (format.name === 'r8') {
    // 1 チャンネルの非圧縮（一番上の段だけ）。行の詰めは 1 バイト
    if (body.byteLength !== width * height) throw new Error('Label texture data size is invalid.');
    texture = new THREE.DataTexture(body, width, height, THREE.RedFormat, THREE.UnsignedByteType);
    texture.unpackAlignment = 1;
    texture.minFilter = THREE.LinearFilter;
  } else {
    if (body.byteLength !== width * height * 4) throw new Error('Label texture data size is invalid.');
    texture = new THREE.DataTexture(body, width, height, THREE.RGBAFormat, THREE.UnsignedByteType);
    texture.minFilter = THREE.LinearFilter;
  }
  // 色の画像の色は sRGB、透明度（α・透明度の画像の 1 チャンネル目）はそのままの値（PNG の作り方と同じ）
  texture.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  texture.flipY = false;
  texture.generateMipmaps = false;
  texture.wrapS = THREE.ClampToEdgeWrapping;
  texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.magFilter = THREE.LinearFilter;
  texture.userData.lo4PartFormat = format.name;
  texture.needsUpdate = true;
  return texture;
}

let bodyTrimLabelCombinerState = null;
function bodyTrimLabelCombiner() {
  // 合わせる場面は 1 つを使い回す（シェーダーを作るのはページで 1 回）
  if (bodyTrimLabelCombinerState) return bodyTrimLabelCombinerState;
  const material = new THREE.ShaderMaterial({
    uniforms: {
      baseMap: {value: null}, alphaMap: {value: null}, hasBase: {value: false}, hasAlpha: {value: false},
      hasOverride: {value: false}, overrideColor: {value: new THREE.Vector3(1, 1, 1)},
    },
    vertexShader: ['varying vec2 vUv;', 'void main() {', '  vUv = uv;',
      '  gl_Position = vec4(position.xy, 0.0, 1.0);', '}'].join('\n'),
    fragmentShader: ['uniform sampler2D baseMap;', 'uniform sampler2D alphaMap;', 'uniform bool hasBase;',
      'uniform bool hasAlpha;', 'uniform bool hasOverride;', 'uniform vec3 overrideColor;', 'varying vec2 vUv;',
      'void main() {',
      '  vec4 base = hasBase ? texture2D(baseMap, vUv) : vec4(1.0);',
      '  float alpha = base.a * (hasAlpha ? texture2D(alphaMap, vUv).r : 1.0);',
      '  gl_FragColor = vec4(hasOverride ? overrideColor : base.rgb, alpha);',
      '}'].join('\n'),
    depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  mesh.frustumCulled = false;
  const scene = new THREE.Scene();
  scene.add(mesh);
  bodyTrimLabelCombinerState = {material, scene, camera: new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1)};
  return bodyTrimLabelCombinerState;
}

// ---- BC のまま受け取るゲームの画像（GLB の texture の拡張 LO4FH6_swatch_texture。2026-11-23） ----
// タイヤの法線・複合の画像とホイールの画像は、以前は準備で PNG にして GLB に埋め込んでいた。今は GLB の texture に原本の
// 記録（sha256・作り方 kind・大きさ・原本 1〜2 枚）だけがあり、image は 1×1 の置き換え。GLTFLoader の拡張で受け、
// サーバーから原本の画素（LO4TEX）を受け取り、GPU の 1 回の描画で今までの PNG と同じ RGBA にしてから材質に渡す：
// - rgba：そのまま（BC4 は R を RGB に写して α は 1、BC5 は B が 0。Pillow の RGBA への変換と同じ）。
// - normal：BC5 は XY から正の Z を作り直す（準備の _normal_tables と同じ式）。BC7・RGBA8 は RGB のまま、α は 1。
// - wheel：ベースカラーの α に、透明の画像の明るさ（BC4 は R、ほかは ITU-R 601 の輝度。Pillow の L）を掛ける。
// 部品の材質の画像（部品の色の記録の normal_texture・emission_texture・alpha_texture・carbon_weave.mask の swatch。
// file は「名前.swatch」）も同じ手順で作る：
// - rgb・emission：光り方の模様（ランプの emission_texture）。模様の明るさ（ITU-R 601 の輝度）を灰色にし、emission は
//   形の画像の R を掛ける、α は 1。色は記録の発光の色だけで決める（2026-11-23。模様の画像には色の付いた物があり、
//   MIT_LancerEvoVITME_01 の前照灯の gls_mask_fog_diff は赤の 1 チャンネルのマスクで、前照灯の中が赤く光った）。
// - mask-r・mask-a：R か α を灰色にする。
// 部品の材質の画像は記録の大きさ（以前の PNG と同じく縮めた大きさ）で描く（縮めるのは GPU のミップの選び方に任せる）。
// 出来上がりは色の値をそのまま持つ 8 ビットの RGBA（GLTFLoader が材質の枠ごとに色空間を決める。ミップは GPU で作る）。
// BC を受け取れない GPU や失敗したときは、サーバーに今までと同じ PNG を作らせる（api/local-render/swatch-png）。
const SWATCH_TEXTURE_EXTENSION = 'LO4FH6_swatch_texture';
const SWATCH_KIND_MODES = {rgba: 0, normal: 1, wheel: 2, rgb: 3, emission: 4, 'mask-r': 5, 'mask-a': 6};
// 受け取った数（診断の swatchTextures。passthrough：BC のまま、png：サーバーの PNG、failed：読めなかった）
// bundles：束を受け取った回数、bundled：束で受け取った画像の数、single：1 枚ずつ受け取った数（2026-11-23）
const swatchTextureStats = {passthrough: 0, png: 0, failed: 0, bundles: 0, bundled: 0, single: 0};
const SWATCH_PART_CODES = {bc7: 1, bc4: 2, rgba8: 3, bc5: 4, bc1: 5, bc3: 6, r8: 7, bc4s: 8};
const GLTF_WRAPPINGS = {33071: THREE.ClampToEdgeWrapping, 33648: THREE.MirroredRepeatWrapping, 10497: THREE.RepeatWrapping};

function swatchPassthroughSupported() {
  return renderer.extensions.has('EXT_texture_compression_bptc') && renderer.extensions.has('EXT_texture_compression_rgtc');
}

let swatchConverterState = null;
function swatchConverter() {
  // 変える場面は 1 つを使い回す（シェーダーを作るのはページで 1 回）
  if (swatchConverterState) return swatchConverterState;
  const material = new THREE.ShaderMaterial({
    uniforms: {sourceMap: {value: null}, maskMap: {value: null}, mode: {value: 0}, sourceFormat: {value: 1},
      maskFormat: {value: 1}, encodeSrgb: {value: false}},
    vertexShader: ['varying vec2 vUv;', 'void main() {', '  vUv = uv;',
      '  gl_Position = vec4(position.xy, 0.0, 1.0);', '}'].join('\n'),
    fragmentShader: ['uniform sampler2D sourceMap;', 'uniform sampler2D maskMap;', 'uniform int mode;',
      'uniform int sourceFormat;', 'uniform int maskFormat;', 'uniform bool encodeSrgb;', 'varying vec2 vUv;',
      // sRGB の描き先（書くときに sRGB にする）へ、出来上がりの 8 ビットの値をそのまま残すための逆の変換
      'vec3 srgbToLinear(vec3 c) {',
      '  return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));',
      '}',
      'vec4 swatchRgba(sampler2D map, int format) {',
      '  vec4 value = texture2D(map, vUv);',
      '  if (format == 2 || format == 7) return vec4(value.rrr, 1.0);',
      '  if (format == 4) return vec4(value.rg, 0.0, 1.0);',
      // 符号つきの BC4（-1〜1）は 0〜1 へ（準備の復号と同じ。-1 が黒、1 が白）
      '  if (format == 8) return vec4(vec3(value.r * 0.5 + 0.5), 1.0);',
      '  return value;',
      '}',
      'void main() {',
      '  vec4 base = swatchRgba(sourceMap, sourceFormat);',
      '  if (mode == 1) {',
      '    if (sourceFormat == 4) {',
      '      vec2 xy = texture2D(sourceMap, vUv).rg * 2.0 - 1.0;',
      '      float z = sqrt(max(0.0, 1.0 - dot(xy, xy)));',
      '      gl_FragColor = vec4(xy * 0.5 + 0.5, z * 0.5 + 0.5, 1.0);',
      '    } else {',
      '      gl_FragColor = vec4(base.rgb, 1.0);',
      '    }',
      '  } else if (mode == 2) {',
      '    vec4 mask = swatchRgba(maskMap, maskFormat);',
      '    float level = maskFormat == 2 ? mask.r : dot(mask.rgb, vec3(0.299, 0.587, 0.114));',
      '    gl_FragColor = vec4(base.rgb, base.a * level);',
      '  } else if (mode == 3) {',
      '    gl_FragColor = vec4(vec3(dot(base.rgb, vec3(0.299, 0.587, 0.114))), 1.0);',
      '  } else if (mode == 4) {',
      '    gl_FragColor = vec4(vec3(dot(base.rgb, vec3(0.299, 0.587, 0.114)) * swatchRgba(maskMap, maskFormat).r), 1.0);',
      '  } else if (mode == 5) {',
      '    gl_FragColor = vec4(vec3(base.r), 1.0);',
      '  } else if (mode == 6) {',
      '    gl_FragColor = vec4(vec3(base.a), 1.0);',
      '  } else {',
      '    gl_FragColor = base;',
      '  }',
      '  if (encodeSrgb) gl_FragColor.rgb = srgbToLinear(clamp(gl_FragColor.rgb, 0.0, 1.0));',
      '}'].join('\n'),
    depthTest: false, depthWrite: false, blending: THREE.NoBlending, toneMapped: false,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  mesh.frustumCulled = false;
  const scene = new THREE.Scene();
  scene.add(mesh);
  swatchConverterState = {material, scene, camera: new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1)};
  return swatchConverterState;
}

// 描き先の画素を読み戻す。GPU の処理の終わりをページの糸で待たない（2026-11-28）。以前の readRenderTargetPixels は、
// それまでに頼んだ GPU の処理（ペイントの画像の作成など）がすべて終わるまでページの糸を止めていた（車 1 台で
// 0.15〜0.2 秒）。読み戻す値は同じ。読み終えるまで target を捨てない（呼んだ側が受け取った後に捨てる）。
function readTargetPixelsLater(target, width, height, pixels) {
  return renderer.readRenderTargetPixelsAsync(target, 0, 0, width, height, pixels);
}

// ---- GPU の中だけに中身を持つ画像（2026-11-28 の 2 回目） ----
// 原本の画像（swatch）と飾りの画像（label）は、GPU の 1 回の描画で作った結果を、以前は CPU へ読み戻して DataTexture に
// 入れ、最初の 1 枚でもう一度 GPU へ送っていた（車 1 台で読み戻し 0.1〜0.2 秒・送り直し 約 0.09 秒、ページの糸が止まる）。
// 今は、描き先から GPU の中で写す（copyTextureToTexture。値は読み戻しと同じ 8 ビット。ミップも GPU で作る）。
// 画像は Three.js の DataTexture のまま（画素は持たない。source.dataReady=false で場所だけ取る）なので、写し（clone）・
// 捨て方・資源の数え方は今までと同じ。写しの設定（繰り返し・色空間など）が元と違うと、Three.js は別の GL の画像を
// 空で作るので、その画像は、描く直前（場面の onBeforeRender）に元の画像から GPU の中で写して埋める。
// 元の画像の設定（Three.js の画像の鍵になる物）は、作る前に決めて後から変えない。
const gpuOnlyTextureMasters = new WeakMap();  // 画像（元・写し）→ 中身を持つ元の画像
const gpuOnlyTextureViews = new Set();        // 埋めるかを確かめる写し
const gpuOnlyFilledTextures = new WeakSet();  // 埋めた GL の画像
let gpuOnlyTextureFlushInstalled = false;
const TEXTURE_NEEDS_UPDATE = Object.getOwnPropertyDescriptor(THREE.Texture.prototype, 'needsUpdate');

function markGpuOnlyTexture(texture, master) {
  gpuOnlyTextureMasters.set(texture, master);
  texture.clone = function cloneGpuOnlyTexture() {
    const view = THREE.Texture.prototype.clone.call(this);
    markGpuOnlyTexture(view, master);
    // 設定を変えて needsUpdate を立てたら、描く前に確かめ直す
    Object.defineProperty(view, 'needsUpdate', {
      configurable: true,
      set(value) {
        TEXTURE_NEEDS_UPDATE.set.call(this, value);
        if (value === true) gpuOnlyTextureViews.add(this);
      },
    });
    gpuOnlyTextureViews.add(view);
    view.addEventListener('dispose', () => gpuOnlyTextureViews.delete(view));
    return view;
  };
}

// 描く直前に、元と別の GL の画像になった写しを、元の画像から GPU の中で埋める。
function flushGpuOnlyTextureViews() {
  if (!gpuOnlyTextureViews.size) return;
  let copied = false;
  for (const view of [...gpuOnlyTextureViews]) {
    const master = gpuOnlyTextureMasters.get(view);
    const masterGl = master && renderer.properties.has(master) ? renderer.properties.get(master).__webglTexture : null;
    if (!masterGl) continue;  // 元を捨てた（写しは使われない）。次の描画で確かめる
    gpuOnlyTextureViews.delete(view);
    renderer.initTexture(view);
    const viewGl = renderer.properties.get(view).__webglTexture;
    if (!viewGl || viewGl === masterGl || gpuOnlyFilledTextures.has(viewGl)) continue;
    renderer.copyTextureToTexture(master, view);
    gpuOnlyFilledTextures.add(viewGl);
    copied = true;
  }
  // 写すときに framebuffer を外すので、今の描き先を付け直す
  if (copied) {
    renderer.setRenderTarget(renderer.getRenderTarget(), renderer.getActiveCubeFace(), renderer.getActiveMipmapLevel());
  }
}

// 描き先 target の中身を持つ、GPU の中だけの画像を作る。settings は Three.js の画像の設定（作った後に変えない）。
function gpuOnlyTextureFromTarget(target, width, height, settings) {
  if (!gpuOnlyTextureFlushInstalled) {
    gpuOnlyTextureFlushInstalled = true;
    const previous = scene.onBeforeRender;
    scene.onBeforeRender = function onBeforeRenderGpuOnly(...args) {
      flushGpuOnlyTextureViews();
      return previous.apply(this, args);
    };
  }
  const texture = new THREE.DataTexture(null, width, height, THREE.RGBAFormat, THREE.UnsignedByteType);
  Object.assign(texture, settings);
  texture.source.dataReady = false;
  texture.needsUpdate = true;
  markGpuOnlyTexture(texture, texture);
  renderer.initTexture(texture);
  renderer.copyTextureToTexture(target.texture, texture);
  gpuOnlyFilledTextures.add(renderer.properties.get(texture).__webglTexture);
  return texture;
}

// 原本の画像（1〜2 枚）を、GPU の 1 回の描画で 8 ビットの RGBA にする（ラベルの合わせ方と同じ手順）。
// settings（画像の設定。色空間・繰り返し・標本の仕方）を渡すと、GPU の中だけの画像にする（読み戻さない）。
// 渡さないとき（色空間を前もって決められない画像）は、今までどおり読み戻して DataTexture にする。
async function convertSwatchTexture(kind, parts, width, height, settings = null) {
  const converter = swatchConverter();
  const uniforms = converter.material.uniforms;
  uniforms.sourceMap.value = parts[0];
  uniforms.maskMap.value = parts[1] || parts[0];
  uniforms.mode.value = SWATCH_KIND_MODES[kind];
  uniforms.sourceFormat.value = SWATCH_PART_CODES[parts[0].userData.lo4PartFormat] || 1;
  uniforms.maskFormat.value = SWATCH_PART_CODES[(parts[1] || parts[0]).userData.lo4PartFormat] || 1;
  const srgb = settings?.colorSpace === THREE.SRGBColorSpace;
  uniforms.encodeSrgb.value = srgb;
  // 値をそのまま書く描き先（色空間の変換をしない）。sRGB の画像にするときは sRGB の描き先（シェーダーが線形へ戻して
  // 書くので、書くときの変換で元の 8 ビットの値になる。写す先の形式と同じにする）
  const target = new THREE.WebGLRenderTarget(width, height, {
    colorSpace: srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace, depthBuffer: false, stencilBuffer: false,
    generateMipmaps: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter,
  });
  const previous = renderer.getRenderTarget();
  const pixels = settings ? null : new Uint8Array(width * height * 4);
  let reading = null;
  let texture = null;
  try {
    renderer.setRenderTarget(target);
    renderer.render(converter.scene, converter.camera);
    if (settings) texture = gpuOnlyTextureFromTarget(target, width, height, settings);
    else reading = readTargetPixelsLater(target, width, height, pixels);
  } finally {
    renderer.setRenderTarget(previous);
    uniforms.sourceMap.value = null;
    uniforms.maskMap.value = null;
    uniforms.encodeSrgb.value = false;
    if (!reading) target.dispose();
  }
  if (texture) {
    if (viewerDisposed) {
      texture.dispose();
      throw new Error('Viewer closed.');
    }
    return trackTexture(texture);
  }
  try {
    await reading;
  } finally {
    target.dispose();
  }
  if (viewerDisposed) throw new Error('Viewer closed.');
  return trackTexture(new THREE.DataTexture(pixels, width, height, THREE.RGBAFormat, THREE.UnsignedByteType));
}

// settings：GPU の中だけの画像にするときの画像の設定（swatchTextureSettings。null なら読み戻して DataTexture にする）。
async function loadSwatchTexture(desc, settings = null) {
  const kind = String(desc?.kind || '');
  const sources = Array.isArray(desc?.sources) ? desc.sources : [];
  const width = Number(desc?.width);
  const height = Number(desc?.height);
  const shas = sources.map(source => String(source?.sha256 || ''));
  if (!(kind in SWATCH_KIND_MODES) || !shas.length || shas.some(sha => !/^[0-9a-f]{64}$/.test(sha))
      || !Number.isInteger(width) || !Number.isInteger(height) || width < 1 || height < 1
      || Math.max(width, height) > renderer.capabilities.maxTextureSize) {
    throw new Error('Game texture record is invalid.');
  }
  if (swatchPassthroughSupported()) {
    const parts = [];
    try {
      // 原本 1〜2 枚は同時に頼む（同じ回で頼んだ分は 1 回の束で受け取る）
      const settled = await Promise.allSettled(shas.map(sha => fetchBodyTrimLabelPart(`./api/local-render/swatch/${sha}`, false)));
      for (const result of settled) if (result.status === 'fulfilled') parts.push(result.value);
      const failure = settled.find(result => result.status === 'rejected');
      if (failure) throw failure.reason;
      if (viewerDisposed) throw new Error('Viewer closed.');
      const texture = await convertSwatchTexture(kind, parts, width, height, settings);
      texture.userData.lo4SwatchPassthrough = true;
      swatchTextureStats.passthrough += 1;
      return texture;
    } catch (error) {
      if (viewerDisposed) throw error;
      console.warn('BC のまま受け取ったゲームの画像を変えられませんでした。PNG を使います。', error);
    } finally {
      for (const part of parts) part.dispose();
    }
  }
  let texture;
  try {
    texture = await loadTexture(`./api/local-render/swatch-png/${kind}/${shas.join('/')}`, false);
  } catch (error) {
    if (!viewerDisposed) swatchTextureStats.failed += 1;
    throw error;
  }
  texture.userData.lo4SwatchPassthrough = false;
  swatchTextureStats.png += 1;
  return texture;
}

// GLTFLoader が材質の枠ごとに決める画像の色空間（GLTFLoader の assignTexture と同じ。色の枠は sRGB、ほかは線形）。
// 画像の番号ごとに、使う枠の色空間を集める。枠で使われない画像は線形（DataTexture の既定）のまま。
const GLTF_SRGB_TEXTURE_SLOTS = new Set(['baseColorTexture', 'emissiveTexture', 'sheenColorTexture', 'specularColorTexture']);
function gltfTextureColorSpaces(json) {
  const spaces = new Map();
  const visit = (value, slot) => {
    if (Array.isArray(value)) {
      for (const item of value) visit(item, slot);
      return;
    }
    if (!value || typeof value !== 'object') return;
    if (slot && slot.endsWith('Texture') && Number.isInteger(value.index)) {
      if (!spaces.has(value.index)) spaces.set(value.index, new Set());
      spaces.get(value.index).add(GLTF_SRGB_TEXTURE_SLOTS.has(slot) ? THREE.SRGBColorSpace : THREE.NoColorSpace);
    }
    for (const [key, item] of Object.entries(value)) visit(item, key);
  };
  visit(json?.materials || [], '');
  return spaces;
}

// GLB の texture の設定（標本の仕方・繰り返し・色空間）。GPU の中だけの画像は、作る前にこの設定にして後から変えない。
// 色の枠と線形の枠の両方で使う画像は、色空間を前もって決められないので null（今までどおり読み戻す）。
function swatchTextureSettings(parser, textureIndex, textureDef) {
  if (!parser.lo4TextureColorSpaces) parser.lo4TextureColorSpaces = gltfTextureColorSpaces(parser.json);
  const spaces = parser.lo4TextureColorSpaces.get(textureIndex);
  if (spaces && spaces.size > 1) return null;
  const sampler = (parser.json.samplers || [])[textureDef.sampler] || {};
  return {
    flipY: false, magFilter: THREE.LinearFilter, minFilter: THREE.LinearMipmapLinearFilter,
    wrapS: GLTF_WRAPPINGS[sampler.wrapS] || THREE.RepeatWrapping,
    wrapT: GLTF_WRAPPINGS[sampler.wrapT] || THREE.RepeatWrapping,
    generateMipmaps: true, anisotropy: 1,
    colorSpace: spaces ? [...spaces][0] : THREE.NoColorSpace,
  };
}

// GLTFLoader の拡張：LO4FH6_swatch_texture の付いた texture を、原本の画像から作る（材質のシェーダーは変えない）。
function swatchTexturePlugin(parser) {
  return {
    name: SWATCH_TEXTURE_EXTENSION,
    loadTexture(textureIndex) {
      const textureDef = parser.json.textures?.[textureIndex];
      const desc = textureDef?.extensions?.[SWATCH_TEXTURE_EXTENSION];
      if (!desc) return null;
      const settings = swatchTextureSettings(parser, textureIndex, textureDef);
      return loadSwatchTexture(desc, settings).then(texture => {
        texture.name = textureDef.name || '';
        parser.associations.set(texture, {textures: textureIndex});
        // GPU の中だけの画像は、作るときに設定済み（設定を変えると Three.js が中身の無い画像を作り直す）
        if (gpuOnlyTextureMasters.has(texture)) return texture;
        const sampler = (parser.json.samplers || [])[textureDef.sampler] || {};
        texture.flipY = false;
        texture.name = textureDef.name || '';
        texture.magFilter = THREE.LinearFilter;
        texture.minFilter = THREE.LinearMipmapLinearFilter;
        texture.wrapS = GLTF_WRAPPINGS[sampler.wrapS] || THREE.RepeatWrapping;
        texture.wrapT = GLTF_WRAPPINGS[sampler.wrapT] || THREE.RepeatWrapping;
        texture.generateMipmaps = true;
        texture.anisotropy = 1;
        texture.needsUpdate = true;
        parser.associations.set(texture, {textures: textureIndex});
        return texture;
      }).catch(error => {
        // 画像が無いまま描く（GLTFLoader の画像の失敗と同じ扱い）
        if (!viewerDisposed) console.warn('ゲームの画像を読めませんでした。', error);
        return null;
      });
    },
  };
}

// 車体の形の GLB の、範囲の外の UV を 16 ビットに詰めた accessor（tools/livery/glb_quantize.py。extras に
// [U の最小, U の幅, V の最小, V の幅]）を、読み込むときに小数へ戻す（2026-11-28）。法線・[0, 1] の UV など、
// 正規化した整数のままの属性は GPU が小数に戻す（GLTFLoader の KHR_mesh_quantization）。
// 位置（POSITION）は GLB 全体で 1 つの格子の 16 ビットの符号付き整数（extras に [X の中心, X の半幅, Y の中心,
// Y の半幅, Z の中心, Z の半幅]、byteStride 8）で、読み込むときに 32 ビットの小数へ戻す（2026-11-28）。範囲（min・max）
// は GLTFLoader が属性を読む前に求めるので、先に文書の min・max を小数に直し、正規化の印を外しておく。
const TEXCOORD_AFFINE_KEY = 'lo4fh6_texcoord_affine';
const POSITION_AFFINE_KEY = 'lo4fh6_position_affine';
function positionGrid(accessor) {
  const grid = accessor?.extras?.[POSITION_AFFINE_KEY];
  if (grid === undefined) return null;
  if (!Array.isArray(grid) || grid.length !== 6 || grid.some(value => typeof value !== 'number' || !Number.isFinite(value))
      || accessor.componentType !== 5122 || accessor.type !== 'VEC3') {
    throw new Error('車体の GLB の位置の戻し方が不正です');
  }
  return grid;
}
function texcoordAffinePlugin(parser) {
  const positionGrids = new Map();
  (parser.json.accessors || []).forEach((accessor, accessorIndex) => {
    const grid = positionGrid(accessor);
    if (!grid) return;
    positionGrids.set(accessorIndex, grid);
    for (const key of ['min', 'max']) {
      if (Array.isArray(accessor[key]) && accessor[key].length === 3) {
        accessor[key] = accessor[key].map((value, axis) => grid[axis * 2] + grid[axis * 2 + 1] * Math.max(value / 32767, -1));
      }
    }
    accessor.normalized = false;
  });
  const loadAccessor = parser.loadAccessor.bind(parser);
  parser.loadAccessor = accessorIndex => loadAccessor(accessorIndex).then(attribute => {
    const grid = positionGrids.get(accessorIndex);
    if (grid) {
      const source = attribute?.isInterleavedBufferAttribute ? attribute.data.array : attribute?.array;
      if (!(source instanceof Int16Array) || attribute.itemSize !== 3) {
        throw new Error('車体の GLB の位置の戻し方が不正です');
      }
      const stride = attribute.isInterleavedBufferAttribute ? attribute.data.stride : 3;
      const offset = attribute.isInterleavedBufferAttribute ? attribute.offset : 0;
      const count = attribute.count;
      const values = new Float32Array(count * 3);
      const [centerX, halfX, centerY, halfY, centerZ, halfZ] = grid;
      for (let index = 0, at = offset; index < count; index += 1, at += stride) {
        values[index * 3] = centerX + halfX * Math.max(source[at] / 32767, -1);
        values[index * 3 + 1] = centerY + halfY * Math.max(source[at + 1] / 32767, -1);
        values[index * 3 + 2] = centerZ + halfZ * Math.max(source[at + 2] / 32767, -1);
      }
      return new THREE.BufferAttribute(values, 3, false);
    }
    const affine = parser.json.accessors?.[accessorIndex]?.extras?.[TEXCOORD_AFFINE_KEY];
    if (!affine) return attribute;
    if (!Array.isArray(affine) || affine.length !== 4 || !attribute || attribute.isInterleavedBufferAttribute
        || attribute.itemSize !== 2 || !(attribute.array instanceof Uint16Array) || !attribute.normalized) {
      throw new Error('車体の GLB の UV の戻し方が不正です');
    }
    const [lowU, spanU, lowV, spanV] = affine.map(Number);
    const source = attribute.array;
    const values = new Float32Array(source.length);
    for (let index = 0; index < source.length; index += 2) {
      values[index] = lowU + spanU * (source[index] / 65535);
      values[index + 1] = lowV + spanV * (source[index + 1] / 65535);
    }
    return new THREE.BufferAttribute(values, 2, false);
  });
  return {name: 'LO4FH6_texcoord_affine'};
}

// ページの GLB はすべてこの読み手で読む（BC のまま渡すゲームの画像の拡張と、詰めた UV を戻す拡張を付ける）。
function newGltfLoader() {
  return new GLTFLoader().register(swatchTexturePlugin).register(texcoordAffinePlugin).register(tireReliefPlugin)
    .register(tireLineMaskPlugin);
}

function srgbByteToLinear(value) {
  const v = Math.min(255, Math.max(0, Number(value) || 0)) / 255;
  return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
}

async function combineBodyTrimLabel(base, alpha, overrideSrgb8, width, height) {
  const combiner = bodyTrimLabelCombiner();
  const uniforms = combiner.material.uniforms;
  const override = Array.isArray(overrideSrgb8) && overrideSrgb8.length === 3 ? overrideSrgb8 : null;
  uniforms.baseMap.value = base;
  uniforms.hasBase.value = Boolean(base);
  uniforms.alphaMap.value = alpha;
  uniforms.hasAlpha.value = Boolean(alpha);
  uniforms.hasOverride.value = Boolean(override);
  if (override) uniforms.overrideColor.value.set(...override.map(srgbByteToLinear));
  // sRGB の 8 ビットの描き先に描き（書くときに sRGB にする）、そのままの値を GPU の中だけの画像へ写す（2026-11-28 の
  // 2 回目。以前は読み戻して DataTexture にしていた。値・設定は同じ）
  const target = new THREE.WebGLRenderTarget(width, height, {
    colorSpace: THREE.SRGBColorSpace, depthBuffer: false, stencilBuffer: false, generateMipmaps: false,
    minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter,
  });
  const previous = renderer.getRenderTarget();
  let texture;
  try {
    renderer.setRenderTarget(target);
    renderer.render(combiner.scene, combiner.camera);
    texture = gpuOnlyTextureFromTarget(target, width, height, {
      colorSpace: THREE.SRGBColorSpace, flipY: false, wrapS: THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping,
      minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true,
      anisotropy: qualityProfile().anisotropy,
    });
  } finally {
    renderer.setRenderTarget(previous);
    uniforms.baseMap.value = null;
    uniforms.alphaMap.value = null;
    target.dispose();
  }
  if (viewerDisposed) {
    texture.dispose();
    throw new Error('Viewer closed.');
  }
  return trackTexture(texture);
}

async function loadBodyTrimLabelTexture(url, label) {
  const parts = label?.parts && typeof label.parts === 'object' ? label.parts : {};
  const formats = Object.values(parts).map(part => String(part?.format || ''));
  const width = Number(label?.width);
  const height = Number(label?.height);
  // 色の画像（base）は sRGB のまま読む。BC1・BC3・R8 は 2026-11-29 から
  const supported = formats.length > 0
    && Object.entries(parts).every(([part, entry]) => ['bc7', 'bc4', 'rgba8', 'bc1', 'bc3', 'r8'].includes(String(entry?.format || ''))
      && partFormatSupported(String(entry?.format || ''), part === 'base'))
    && Number.isInteger(width) && Number.isInteger(height) && width > 0 && height > 0
    && Math.max(width, height) <= renderer.capabilities.maxTextureSize;
  if (!supported) return loadTexture(`${url}?png=1`, true);
  const settled = await Promise.allSettled(['base', 'alpha'].map(part => (parts[part]
    ? fetchBodyTrimLabelPart(`${url}?part=${part}`, part === 'base') : Promise.resolve(null))));
  const [base, alpha] = settled.map(result => (result.status === 'fulfilled' ? result.value : null));
  try {
    const failure = settled.find(result => result.status === 'rejected');
    if (failure) throw failure.reason;
    if (viewerDisposed) throw new Error('Viewer closed.');
    return await combineBodyTrimLabel(base, alpha, label.override_srgb8, width, height);
  } catch (error) {
    if (viewerDisposed) throw error;
    return loadTexture(`${url}?png=1`, true);
  } finally {
    base?.dispose();
    alpha?.dispose();
  }
}

// 部品の材質の画像を、BC のまま受け取って作る（loadTexture で PNG を読んだときと同じ設定にする）。
async function loadBodyTrimSwatchTexture(desc, color) {
  if (!desc) throw new Error('Game texture record is missing.');
  const settings = {
    colorSpace: color ? THREE.SRGBColorSpace : THREE.NoColorSpace, flipY: false,
    wrapS: THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping,
    minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true,
    anisotropy: color ? qualityProfile().anisotropy : 1,
  };
  const texture = await loadSwatchTexture(desc, settings);
  // GPU の中だけの画像は、作るときに同じ設定にしてある（変えると Three.js が中身の無い画像を作り直す）
  if (gpuOnlyTextureMasters.has(texture)) return texture;
  texture.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  texture.flipY = false;
  texture.wrapS = THREE.ClampToEdgeWrapping;
  texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = color ? qualityProfile().anisotropy : 1;
  texture.needsUpdate = true;
  return texture;
}

// ---- 部品の陰の画像（Carbin の AOMapInfo。2026-11-29） ----
// 車体の GLB の場面の extras の lo4fh6_part_ao（準備の independent_chassis/part_ao_maps.py）に、ModelBin ごとの陰の画像
// （車の ZIP の Textures/AO。R8・BC4 が主）の記録がある。ゲームは置き場所ごとに陰の画像を渡し、メッシュの UV の
// 3 番目（TEXCOORD_2。GLB では uv2）で貼る。材質は部品の間で共有するので、全部の陰の画像を 1 枚の 1 チャンネルの画像
// （GPU の中だけ）にまとめ、メッシュの uv2 をその中の位置へ写す。陰の画像の無いメッシュの uv2 は白い所を指す。
// Three.js の aoMap として、拡散と映り込み（環境の光）に掛ける（直接の光には掛けない）。強さは原本の値のまま（1）。
// 強さ・掛ける先は Xbox の見本（4354・3960、ゲーム風・Xbox風の照明）で、陰なし・強さ 1・塗装だけ 0.4・映り込みだけの 4 組を
// 比べて決めた（2026-11-29）。外板の色（ΔE・明るさ）は 4 組とも差 0.4 以内で、隙間・ホイールハウス・下回りの陰は強さ 1 が一番
// はっきり付くので、強さ 1 で拡散と映り込みの両方に掛ける。
const PART_AO_KEY = 'lo4fh6_part_ao';
const PART_AO_INTENSITY = 1.0;
// 白い区画の大きさ（画素。何も描かない所は白で消してあるが、必ず 1 つ白い所を取っておく）
const PART_AO_WHITE = 4;
// 診断の partAo（maps：まとめた数、failed：読めなかった数、mapped：陰を写したメッシュの形、white：白を指した形、
// materials：陰を掛けた材質、atlas：まとめた画像の一辺）
const partAoStats = {maps: 0, failed: 0, mapped: 0, white: 0, materials: 0, atlas: 0};
let partAoAtlas = null;
let partAoAtlasPending = null;

function partAoRecord(scene) {
  const record = scene?.userData?.[PART_AO_KEY];
  return record && record.version === 1 && record.uv_channel === 2 && Array.isArray(record.maps) && record.maps.length
    && record.models && typeof record.models === 'object' ? record : null;
}

// 棚に並べる詰め方。大きい物から、行ごとに左から置く。入らなければ一辺を倍に、上限でも入らなければ全部を半分にする。
function packPartAoAtlas(sizes) {
  const limit = Math.min(4096, renderer.capabilities.maxTextureSize || 4096);
  for (let shrink = 1; shrink <= 16; shrink *= 2) {
    const items = sizes.map(([width, height], index) => ({index, width: Math.max(1, Math.ceil(width / shrink)),
      height: Math.max(1, Math.ceil(height / shrink))}));
    items.push({index: -1, width: PART_AO_WHITE, height: PART_AO_WHITE});
    items.sort((a, b) => b.height - a.height || b.width - a.width);
    for (let size = 256; size <= limit; size *= 2) {
      const rects = new Map();
      let x = 0, y = 0, row = 0, fits = true;
      for (const item of items) {
        if (item.width > size) { fits = false; break; }
        if (x + item.width > size) { y += row; x = 0; row = 0; }
        if (y + item.height > size) { fits = false; break; }
        rects.set(item.index, {x, y, width: item.width, height: item.height});
        x += item.width;
        row = Math.max(row, item.height);
      }
      if (fits) return {size, rects};
    }
  }
  return null;
}

function disposePartAoAtlas() {
  if (partAoAtlas) partAoAtlas.target.dispose();
  partAoAtlas = null;
}

async function buildPartAoAtlas(record, key) {
  const layout = packPartAoAtlas(record.maps.map(desc => [Number(desc.width) || 1, Number(desc.height) || 1]));
  if (!layout) return null;
  const settled = await Promise.allSettled(record.maps.map(desc => {
    const sha = String(desc?.sources?.[0]?.sha256 || '');
    if (desc?.kind !== 'mask-r' || !/^[0-9a-f]{64}$/.test(sha)) return Promise.reject(new Error('Part AO record is invalid.'));
    return fetchBodyTrimLabelPart(`./api/local-render/swatch/${sha}`, false);
  }));
  if (viewerDisposed) {
    for (const result of settled) if (result.status === 'fulfilled') result.value.dispose();
    throw new Error('Viewer closed.');
  }
  const target = new THREE.WebGLRenderTarget(layout.size, layout.size, {format: THREE.RedFormat,
    type: THREE.UnsignedByteType, depthBuffer: false, stencilBuffer: false, generateMipmaps: false,
    minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.ClampToEdgeWrapping,
    wrapT: THREE.ClampToEdgeWrapping});
  target.texture.colorSpace = THREE.NoColorSpace;
  target.texture.channel = 2;
  const material = new THREE.ShaderMaterial({
    uniforms: {sourceMap: {value: null}, signedSource: {value: false}, sourceChannel: {value: 0},
      sourceScale: {value: 1}},
    vertexShader: 'varying vec2 vUv;\nvoid main() {\n  vUv = position.xy * 0.5 + 0.5;\n  gl_Position = vec4(position.xy, 0.0, 1.0);\n}',
    // 陰の値（記録の channel。BC4・R8 は R、BC7 は B、ホイールの BC7 は A。符号つきの BC4 は 0〜1 へ）
    fragmentShader: 'uniform sampler2D sourceMap;\nuniform bool signedSource;\nuniform int sourceChannel;\n'
      + 'uniform float sourceScale;\nvarying vec2 vUv;\nvoid main() {\n'
      + '  vec4 texel = texture2D(sourceMap, vUv);\n'
      + '  float value = sourceChannel == 3 ? texel.a : (sourceChannel == 2 ? texel.b : texel.r);\n  if (signedSource) value = value * 0.5 + 0.5;\n'
      // 開けた面を白にそろえる倍率（準備の _part_ao_scale）
      + '  value = min(1.0, value * sourceScale);\n'
      + '  gl_FragColor = vec4(value, value, value, 1.0);\n}',
    depthTest: false, depthWrite: false,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  quad.frustumCulled = false;
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const previousTarget = renderer.getRenderTarget();
  const previousClear = renderer.getClearColor(new THREE.Color());
  const previousAlpha = renderer.getClearAlpha();
  const previousAutoClear = renderer.autoClear;
  let drawn = 0, failed = 0;
  try {
    renderer.autoClear = false;
    renderer.setClearColor(0xffffff, 1);
    target.viewport.set(0, 0, layout.size, layout.size);
    renderer.setRenderTarget(target);
    renderer.clear(true, false, false);
    settled.forEach((result, index) => {
      const rect = layout.rects.get(index);
      if (result.status !== 'fulfilled' || !rect) { failed += 1; return; }
      material.uniforms.sourceMap.value = result.value;
      material.uniforms.signedSource.value = result.value.userData?.lo4PartFormat === 'bc4s';
      material.uniforms.sourceChannel.value = ({b: 2, a: 3})[record.maps[index]?.channel] ?? 0;
      const scale = Number(record.maps[index]?.scale);
      // 上限は準備の PART_AO_SCALE_WIDE_LIMIT（値の幅が狭い陰の画像だけ 3 より大きい。2026-12-07）
      material.uniforms.sourceScale.value = Number.isFinite(scale) && scale >= 1 && scale <= 8 ? scale : 1;
      // 描き先の行 0 が画像の v=0（ほかの部品の画像と同じく flipY なし）
      target.viewport.set(rect.x, rect.y, rect.width, rect.height);
      renderer.setRenderTarget(target);
      renderer.render(quad, camera);
      drawn += 1;
    });
  } finally {
    renderer.setRenderTarget(previousTarget);
    renderer.setClearColor(previousClear, previousAlpha);
    renderer.autoClear = previousAutoClear;
    material.dispose();
    quad.geometry.dispose();
    for (const result of settled) if (result.status === 'fulfilled') result.value.dispose();
  }
  partAoStats.maps = drawn;
  partAoStats.failed = failed;
  partAoStats.atlas = layout.size;
  if (!drawn) {
    target.dispose();
    return null;
  }
  const white = layout.rects.get(-1);
  return {key, target, texture: target.texture, size: layout.size, rects: layout.rects,
    white: [(white.x + white.width / 2) / layout.size, (white.y + white.height / 2) / layout.size]};
}

// 車体の GLB の場面（GLTFLoader の scene）の陰の画像をまとめ、メッシュの uv2 を写す。同じ車の同じ記録なら作り直さない。
async function preparePartAo(scene) {
  const record = partAoRecord(scene);
  if (!record) return null;
  const key = record.maps.map(desc => `${desc?.sources?.[0]?.sha256}:${desc?.width}x${desc?.height}`).join('|');
  if (partAoAtlas?.key !== key) {
    if (partAoAtlasPending?.key !== key) {
      const promise = buildPartAoAtlas(record, key);
      partAoAtlasPending = {key, promise};
      promise.catch(() => {});
    }
    const pending = partAoAtlasPending;
    let built = null;
    try {
      built = await pending.promise;
    } finally {
      if (partAoAtlasPending === pending) partAoAtlasPending = null;
    }
    if (partAoAtlas?.key !== key) {
      disposePartAoAtlas();
      partAoAtlas = built;
    } else if (built && built !== partAoAtlas) {
      built.target.dispose();
    }
  }
  const atlas = partAoAtlas;
  if (!atlas || atlas.key !== key) return null;
  scene.traverse(child => {
    const geometry = child.isMesh ? child.geometry : null;
    if (!geometry || geometry.userData.lo4PartAoKey === atlas.key) return;
    const base = String(child.userData?.lo4fh6_original_modelbin_basename || '').toLowerCase();
    const index = base ? record.models[base] : undefined;
    const rect = Number.isInteger(index) ? atlas.rects.get(index) : null;
    const uv = geometry.getAttribute('uv2');
    if (!rect || !uv) return;
    const values = new Float32Array(uv.count * 2);
    const size = atlas.size;
    // 区画の端の画素の中心までに収める（隣の区画の画素と混ざらない）
    for (let i = 0; i < uv.count; i += 1) {
      const u = Math.min(1, Math.max(0, uv.getX(i)));
      const v = Math.min(1, Math.max(0, uv.getY(i)));
      values[i * 2] = (rect.x + 0.5 + u * (rect.width - 1)) / size;
      values[i * 2 + 1] = (rect.y + 0.5 + v * (rect.height - 1)) / size;
    }
    geometry.setAttribute('uv2', new THREE.BufferAttribute(values, 2));
    geometry.userData.lo4PartAoKey = atlas.key;
    partAoStats.mapped += 1;
  });
  return atlas;
}

// 出来上がった場面の材質に陰の画像を掛ける（buildVariantRoot の最後）。陰の画像を写していないメッシュの uv2 は白を指す
// （材質を共有するメッシュで、陰の無い物が暗くならないように）。自前のシェーダーの材質・別の aoMap を持つ材質は変えない。
function applyPartAoMaterials(root) {
  const atlas = partAoAtlas;
  if (!atlas) return;
  const materials = new Set();
  root.traverse(child => {
    if (!child.isMesh || Array.isArray(child.material)) return;
    const material = child.material;
    if (!material?.isMeshStandardMaterial || (material.aoMap && material.aoMap !== atlas.texture)) return;
    const geometry = child.geometry;
    if (geometry.userData.lo4PartAoKey !== atlas.key) {
      const count = geometry.getAttribute('position')?.count || 0;
      const values = new Float32Array(count * 2);
      for (let i = 0; i < count; i += 1) {
        values[i * 2] = atlas.white[0];
        values[i * 2 + 1] = atlas.white[1];
      }
      geometry.setAttribute('uv2', new THREE.BufferAttribute(values, 2));
      geometry.userData.lo4PartAoKey = atlas.key;
      partAoStats.white += 1;
    }
    if (material.aoMap !== atlas.texture) {
      material.aoMap = atlas.texture;
      material.aoMapIntensity = PART_AO_INTENSITY;
      material.needsUpdate = true;
    }
    materials.add(material);
  });
  partAoStats.materials = materials.size;
}

async function preloadSourceBodyTrimTextures() {
  const groups = renderContract?.body_trim_colors?.groups || {};
  const labels = new Map();
  for (const record of Object.values(groups)) {
    const file = String(record?.texture?.file || '');
    if (file.endsWith('.label') && record.texture.label) labels.set(file, record.texture.label);
  }
  // ランプのレンズの溝の法線は色でない画像（sRGB にしない）として読む（2026-11-23）
  // カーボンの織り目の法線（carbon_weave.normal。2026-11-27）も同じ
  // 部品の光り方の画像（part_rmao.texture。2026-11-29）も色でない画像として読む
  const normals = new Set(Object.values(groups).flatMap(record => [String(record?.normal_texture?.file || ''),
    String(record?.carbon_weave?.normal?.file || ''), String(record?.part_rmao?.texture?.file || '')])
    .concat(stockLiveryRmaoFiles()).filter(Boolean));
  // BC のまま受け取る部品の材質の画像（file が「名前.swatch」。記録の swatch から GPU で作る。2026-11-23）
  const swatches = new Map();
  for (const record of Object.values(groups)) {
    for (const entry of [record?.carbon_weave?.mask, record?.carbon_weave?.normal, record?.alpha_texture,
      record?.normal_texture, record?.emission_texture, record?.part_rmao?.texture]) {
      const file = String(entry?.file || '');
      if (file.endsWith('.swatch') && entry.swatch) swatches.set(file, entry.swatch);
    }
  }
  const files = [...new Set(Object.values(groups).flatMap(record => [record?.texture?.file,
    record?.carbon_weave?.mask?.file, record?.carbon_weave?.normal?.file, record?.alpha_texture?.file,
    record?.normal_texture?.file,
    record?.emission_texture?.file, record?.part_rmao?.texture?.file]).concat(stockLiveryTextureFiles())
    .filter(file => /^[0-9a-f]{64}\.(png|bc7|label|swatch)$/.test(String(file || '')) && !sourceBodyTrimTextures.has(file)))];
  // 仕上げの模様・光り方・凹凸の画像も同時に読む（2026-11-29）
  const finishLoad = preloadFinishTextures();
  await Promise.all(files.map(async file => {
    try {
      const url = `./api/local-render/body-trim-texture/${file}`;
      const texture = file.endsWith('.swatch') ? await loadBodyTrimSwatchTexture(swatches.get(file), !normals.has(file))
        : file.endsWith('.label') ? await loadBodyTrimLabelTexture(url, labels.get(file))
        : file.endsWith('.bc7') ? await loadBodyTrimBc7Texture(url) : await loadTexture(url, !normals.has(file));
      sourceBodyTrimTextures.set(file, texture);
    } catch (error) {
      if (viewerDisposed) throw error;
      sourceBodyTrimTextureFailures += 1;
    }
  }));
  await finishLoad;
}

// UVの番号・繰り返し回数ごとに、共有Textureの見え方（clone）を作る。画像の実体は共有。
const sourceBodyTrimTextureViews = new Map();
function sourceBodyTrimTextureView(bodyTrim) {
  const key = bodyTrim.hex;
  if (sourceBodyTrimTextureViews.has(key)) return sourceBodyTrimTextureViews.get(key);
  const view = trackTexture(bodyTrim.texture.clone());
  view.channel = bodyTrim.channel;
  view.wrapS = THREE.RepeatWrapping;
  view.wrapT = THREE.RepeatWrapping;
  const repeat = Array.isArray(bodyTrim.repeat) ? bodyTrim.repeat : [1, 1];
  view.repeat.set(Number(repeat[0]) || 1, Number(repeat[1]) || 1);
  // カーボンの織り目の向き（UV_Orientation。キー bodyTrim.hex に入っている。2026-11-27）
  if (Number.isFinite(Number(bodyTrim.rotation))) view.rotation = Number(bodyTrim.rotation);
  view.needsUpdate = true;
  sourceBodyTrimTextureViews.set(key, view);
  return view;
}

// ペイントの名前の分かった記録（Mirror・Brakes）の描画用の色（Python の named_paint_groups）。
// 記録が無い・色が分からない場合は null（従来の描き方のまま）。
function namedPaintGroup(name) {
  const proof = renderContract?.named_paint_groups;
  if (proof?.schema !== 'lo4fh6.named-paint-groups.v1') return null;
  const group = proof.groups?.[name];
  const hex = String(group?.display_rgba_hex || '');
  if (!/^#[0-9a-f]{8}$/i.test(hex)) return null;
  return {...group, hex: hex.toLowerCase(), color: Number.parseInt(hex.slice(1, 7), 16)};
}

// 結び付けが Mirror で、出典がミラーの ModelBin（wingMirror・mirrorBase 等）の部品か。
function namedMirrorPaintMesh(mesh) {
  const group = namedPaintGroup('Mirror');
  if (!group) return false;
  const binding = String(mesh?.userData?.lo4fh6_material_binding_hash
    || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
  if (!binding || binding !== String(group.binding_hash_hex || '').toUpperCase()) return false;
  const source = String(mesh?.userData?.lo4_source_entry || mesh?.geometry?.userData?.lo4_source_entry
    || mesh?.userData?.lo4fh6_source_entry || '').toLowerCase().replace(/\\/g, '/');
  return /(^|\/)[^/]*mirror[^/]*\.modelbin$/.test(source);
}

function neutralSurfaceMaterialOptions(profile) {
  if (profile === 'source_named_mirror_paint') {
    const group = namedPaintGroup('Mirror');
    if (!group) throw new Error('ペイントの Mirror の記録の色がありません');
    // 光沢・金属度は車体の地の色と同じ決め方（記録の仕上げの材質の候補）。
    const candidate = basePaintViewerCandidate({material_name: group.material_name,
      shader_family: group.shader_family, viewer_candidate: group.viewer_candidate || {}});
    return { color: group.color,
      roughness: boundedMaterialValue(candidate.roughness, 0.42),
      metalness: boundedMaterialValue(candidate.metalness, 0.05),
      clearcoat: boundedMaterialValue(candidate.clearcoat, 0.0),
      clearcoatRoughness: boundedMaterialValue(candidate.clearcoat_roughness, 0.0) };
  }
  // FH6原本ManufacturerColorsの「Mirror」slot0が明示一致する研究時のみ。
  // 工場出荷色プレビューであり、保存C_liveryのOEM選択/ゲームShader結果とは区別する。
  if (profile === 'source_mirror_factory_preview') {
    const proof = renderContract?.original_accessory_research;
    const value = String(proof?.mirror_factory_rgb_hex || '');
    if (proof?.schema !== 'lo4fh6.source-original-accessory-mirror-oem-preview.v1'
        || proof?.source_slot !== 'Mirror' || proof?.source_selector !== 0
        || proof?.source_color_available !== true
        || !/^#[0-9a-fA-F]{6}$/.test(value)) {
      throw new Error('原本Mirror工場材質の研究色が未検証です。推測RGBへ代替しません');
    }
    // 元製品のtrim光学パラメータを維持し、色だけ原本パレットプレビューに変更。
    return { color:Number.parseInt(value.slice(1),16), roughness:0.56, metalness:0.18 };
  }
  // ミラーカバーの元carPaintは、車体と同じC_livery由来のベース色を使う。
  // 金属度・粗さは既存trim値のまま。車種専用の色や推測Shader係数を足さない。
  if (profile === 'source_body_color') {
    const raw = rgbaHexToColorNumber(assetRoutingBasePaintColorHex(), 0xc7cbd0);
    return { color: homeSoftBasePaintColor(raw, assetRoutingBasePaint()), roughness: 0.56, metalness: 0.18 };
  }
  switch (profile) {
    case 'dark':
      return { color: 0x11161b, roughness: 0.84, metalness: 0.04 };
    // 原本の材質の記録が無いランプの部品（中立のレンズ用プロファイル）は、透過（transmission）を使わず不透明で描く
    // （2026-11-23）。Three.js は透過の材質が場面に 1 つでもあると、毎回の描画の前に、不透明な部品をすべてもう 1 回、
    // 別の描画先へ描く（透過の段）。その段は材質ごとにシェーダーが 2 つずつ要り、初めて開く車が遅くなっていた。
    // レンズの艶は上塗り（clearcoat）の映り込みで出す（樹脂・ガラスの表面の鏡面反射。地の色はその下の色）。
    // 前照灯は奥の反射板が見える透明のレンズに見立て、少し金属の映り込みを入れる。
    case 'headlight_lens':
      return { color: 0x8a96a1, roughness: 0.06, metalness: 0.35, clearcoat: 1.0, clearcoatRoughness: 0.03 };
    case 'taillight_lens':
      return { color: 0x8c1a22, roughness: 0.10, metalness: 0.0, clearcoat: 1.0, clearcoatRoughness: 0.03 };
    case 'indicator_lens':
      return { color: 0xc06a16, roughness: 0.10, metalness: 0.0, clearcoat: 1.0, clearcoatRoughness: 0.03 };
    case 'bright_metal':
      return { color: 0xc5ccd3, roughness: 0.22, metalness: 0.92 };
    case 'dark_trim':
      return { color: 0x293038, roughness: 0.72, metalness: 0.10 };
    case 'interior':
      return { color: 0x4a555f, roughness: 0.78, metalness: 0.08 };
    default:
      return { color: 0x56616a, roughness: 0.56, metalness: 0.18 };
  }
}

function wheelMetadataForMesh(mesh, key) {
  const primitiveValue = mesh.geometry?.userData?.[key];
  if (primitiveValue !== undefined && primitiveValue !== null && primitiveValue !== '') return primitiveValue;
  return mesh.userData?.[key];
}

function wheelPaintEvidenceRows() {
  const cars = renderContract?.wheel_paint_routing?.routing?.cars || [];
  const rows = [];
  for (const car of cars) {
    for (const row of car?.rows || []) rows.push(row);
  }
  return rows;
}

// 正常版の従来表示は維持。原本署名付きsource-verified比較だけ厳密スコープを採用。
// 公開画質が承認されるまで従来経路を変更しない。
function wheelPaintEvidenceRouteForMaterialId(materialId, mesh) {
  if (wheelSource !== 'source-verified') {
    return wheelPaintEvidenceRouteForMaterialIdLegacy(materialId);
  }
  return sourceBoundWheelPaintRoute(wheelPaintEvidenceRows(), {
    sourceEntry: wheelMetadataForMesh(mesh, 'lo4_source_entry'),
    materialId,
    materialName: wheelMetadataForMesh(mesh, 'lo4_wheel_material_name'),
    sourceModelbinSha256: wheelMetadataForMesh(mesh, 'lo4_wheel_source_modelbin_sha256'),
    materialInstanceSha256: mesh?.material?.userData?.material_instance_sha256,
    // 原本Viewerの自動色経路では無署名の旧合成テスト互換を無効化する。
    requireSourceSignature: true,
  });
}

function wheelPaintEvidenceRouteForMaterialIdLegacy(materialId) {
  const numericId = Number(materialId);
  if (!Number.isInteger(numericId) || numericId < 0) return null;
  const candidates = [];
  for (const row of wheelPaintEvidenceRows()) {
    if (Number(row?.material_id) !== numericId) continue;
    const routeKind = String(row?.route_kind || '');
    if (routeKind === 'axle_paint') {
      const frontGroup = String(row?.front_group || '');
      const rearGroup = String(row?.rear_group || '');
      const token = String(row?.material_token || row?.material_name || '').toLowerCase();
      if (frontGroup && rearGroup) candidates.push({token, routeKind, frontGroup, rearGroup});
    } else if (routeKind === 'generic_binding') {
      const group = String(row?.generic_group || '');
      const token = String(row?.material_token || row?.material_name || '').toLowerCase();
      if (group) candidates.push({token, routeKind, group});
    }
  }
  const signatures = new Map();
  for (const candidate of candidates) {
    const signature = candidate.routeKind === 'axle_paint'
      ? `${candidate.routeKind}:${candidate.frontGroup}:${candidate.rearGroup}`
      : `${candidate.routeKind}:${candidate.group}`;
    if (!signatures.has(signature)) signatures.set(signature, candidate);
  }
  return signatures.size === 1 ? [...signatures.values()][0] : null;
}

function wheelAxleForMesh(mesh) {
  const declared = String(wheelMetadataForMesh(mesh, 'lo4_wheel_morph_axle') || '').toLowerCase();
  if (declared === 'front') return 'Front';
  if (declared === 'rear') return 'Rear';
  const wheelName = String(
    wheelMetadataForMesh(mesh, 'lo4_source_wheel_name')
    || wheelMetadataForMesh(mesh, 'lo4_wheel_morph_wheel')
    || ''
  ).toLowerCase();
  if (wheelName.startsWith('front_') || wheelName.endsWith('_front')) return 'Front';
  if (wheelName.startsWith('rear_') || wheelName.endsWith('_rear')) return 'Rear';
  return '';
}

function wheelStyleEvidenceForMesh(mesh) {
  const partType = String(wheelMetadataForMesh(mesh, 'lo4_part_type') || '').toLowerCase();
  if (partType === 'wheelstyle') return true;
  const wheel = String(wheelMetadataForMesh(mesh, 'lo4_wheel_morph_wheel') || '');
  const materialId = Number(wheelMetadataForMesh(mesh, 'lo4_wheel_material_id'));
  const materialName = String(wheelMetadataForMesh(mesh, 'lo4_wheel_material_name') || '');
  return Boolean(wheel) && (Number.isInteger(materialId) || Boolean(materialName));
}

function wheelPaintRouteForMesh(mesh) {
  if (!wheelStyleEvidenceForMesh(mesh)) return null;
  const axle = wheelAxleForMesh(mesh);
  const materialId = wheelMetadataForMesh(mesh, 'lo4_wheel_material_id');
  const evidence = wheelPaintEvidenceRouteForMaterialId(materialId, mesh);
  if (evidence?.routeKind === 'generic_binding') {
    return { token: evidence.token, group: evidence.group, routeKind: evidence.routeKind, routeSource: 'material-id-evidence' };
  }
  // グループ割当の無い塗装材質：原本MatIの既定色の記録（Pythonが補った場合だけ存在）を使う。
  if (evidence?.routeKind === 'original_mati_default') {
    return { token: evidence.token, group: evidence.group, routeKind: evidence.routeKind, routeSource: 'material-id-evidence' };
  }
  if (evidence?.routeKind === 'axle_paint' && axle) {
    return {
      token: evidence.token,
      group: axle === 'Front' ? evidence.frontGroup : evidence.rearGroup,
      routeKind: evidence.routeKind,
      routeSource: 'material-id-evidence',
    };
  }

  // 厳密原本モードはg_CarUserColor0の検証済み接続以外では色を仮設定しない。
  if (wheelSource === 'source-verified') return null;
  const token = String(wheelMetadataForMesh(mesh, 'lo4_wheel_material_name') || '').replace(/\\/g, '/').split('/').pop().split('|')[0].replace(/\.materialbin$/i, '').toLowerCase();
  const axleChannels = { rim: 1, rim2: 2, inner_rim: 3, hub: 4, lug: 5 };
  const genericGroups = { rim3: 'Rims3', lip: 'RimsLip', detail: 'Wheel1', detail2: 'Wheel2' };
  if (Object.prototype.hasOwnProperty.call(genericGroups, token)) {
    return { token, group: genericGroups[token], routeKind: 'generic_binding', routeSource: 'material-token-fallback' };
  }
  const channel = axleChannels[token];
  if (!channel || !axle) return null;
  return { token, group: `${axle}WheelPaint${channel}`, routeKind: 'axle_paint', routeSource: 'material-token-fallback' };
}

// 外部の色の入力を持たない標準の材質（car_standard）のホイールの部品を、ペイントのホイールの記録の色で描く。
// ゲームはペイントでホイールを塗ると部品の材質を塗装の仕上げに差し替えるとみられ、記録の色のリムが
// サムネイルに出ている Car 634（ピンク）・1069（黒）・3595（赤）のリムは car_standard だった（40 車種で
// 記録が有効なのにリムが塗られていない例は無し）。参照製品 car_model_renderer.cpp の isWheelPaintMesh も
// 材質名（rim・rim2・inner_rim・hub・lug 等）でホイールの塗装に結び付ける（参照のみ）。部品と記録の対応は
// 既存の軸ごとの対応（rim→1、rim2→2、inner_rim→3、hub→4、lug→5）。記録の色が無効（仕上げだけの金などは
// 仕上げの材質の色）・記録が無いペイントは原本のまま。原本の Texture は残し、色と仕上げだけを替える。
const STANDARD_WHEEL_PAINT_CHANNELS = { rim: 1, rim2: 2, inner_rim: 3, hub: 4, lug: 5 };
function standardWheelPaintMaterial(mesh) {
  if (wheelSource !== 'source-verified') return null;
  const material = mesh?.material;
  const family = String(material?.userData?.shader_family || '').toLowerCase();
  if (!family.startsWith('car_standard') || typeof material?.clone !== 'function' || !material.color) return null;
  const token = String(wheelMetadataForMesh(mesh, 'lo4_wheel_material_name') || '').replace(/\\/g, '/')
    .split('/').pop().split('|')[0].replace(/\.materialbin$/i, '').toLowerCase();
  const channel = STANDARD_WHEEL_PAINT_CHANNELS[token];
  const axle = wheelAxleForMesh(mesh);
  if (!channel || !axle) return null;
  const group = `${axle}WheelPaint${channel}`;
  const record = renderContract?.wheel_paint_colors?.groups?.[group];
  if (!record) return null;
  let hex = record.primary_color_enabled === true ? String(record.primary_color_rgba_hex || '') : '';
  if (!hex && Number(record.finish_code_raw) > 0) hex = String(record.finish_material?.material_defined_rgba_hex || '');
  if (!/^#[0-9a-f]{8}$/i.test(hex) || hex.slice(7).toLowerCase() === '00') return null;
  const finish = sourceWheelFinishEvidence(record)?.candidate || null;
  const painted = material.clone();
  painted.color.setHex(Number.parseInt(hex.slice(1, 7), 16));
  if (finish) {
    painted.roughness = finish.roughness;
    painted.metalness = finish.metalness;
    painted.envMapIntensity = finish.envMapIntensity;
    if (record.primary_color_enabled === true) applyCandyWheelLayer(painted, finish.candyLayer);
  }
  painted.userData = {...material.userData, lo4fh6_wheel_standard_material_paint: group};
  painted.needsUpdate = true;
  return {material: painted, group, colorHex: hex.toLowerCase()};
}

function wheelPaintFinishMaterialOptions(record) {
  // rM050: 原本カタログの署名・数値5項目を確認。null/欠落を0(鏡面)と誤解釈しない。
  // 既存の有効な製品描画は数値同一。正確なFH6 BRDFは未証明。
  const evidence = sourceWheelFinishEvidence(record);
  return evidence.candidate;
}

function wheelPaintColorForMesh(mesh) {
  let route = wheelPaintRouteForMesh(mesh);
  if (!route) return null;
  const groups = renderContract?.wheel_paint_colors?.groups || {};
  let record = groups[route.group];
  // 記録の色が無効で仕上げだけが指定されている場合（金・スチール・白・カーボン等）は、仕上げの材質が
  // 持つ色で描く（Python の material_defined_rgba_hex。Car 3645・4313 のサムネイルは金のホイール）。
  const definedHex = String(record?.finish_material?.material_defined_rgba_hex || '');
  if (record && record.primary_color_enabled !== true && Number(record.finish_code_raw) > 0
      && /^#[0-9a-f]{8}$/i.test(definedHex)) {
    record = {...record, primary_color_enabled: true, primary_color_rgba_hex: definedHex,
      color_origin: 'finish-material-defined'};
  }
  // ペイントに有効な記録が無いグループは、このメッシュの原本MatIの既定色を使う
  // （Pythonが原本MatI→親MaterialBin→ShaderBin既定値から補った場合だけ存在）。
  if (!record || record.primary_color_enabled !== true) {
    const matiSha = String(mesh?.material?.userData?.material_instance_sha256 || '').toLowerCase();
    const key = 'OriginalWheelMati:' + matiSha;
    const fallback = /^[0-9a-f]{64}$/.test(matiSha) ? groups[key] : null;
    if (fallback?.color_origin === 'original-wheel-mati-default') {
      route = {...route, group: key};
      record = fallback;
    }
  }
  if (!record || record.primary_color_enabled !== true || !record.primary_color_rgba_hex) return null;
  // カーボン仕上げは織り目の 2 色の平均（準備の側の carbon_display_rgba_hex）で描く。記録の色そのままだと、
  // 灰色のユーザーの色が銀色に見えていた（ゲームではほぼ黒）。
  // 記録そのものに色がある（ユーザーの色）ときだけ。仕上げの材質の色で描く記録は上書きしない。
  const carbonHex = String(record.carbon_display_rgba_hex || '');
  if (/^#[0-9a-f]{8}$/i.test(carbonHex) && groups[route.group]?.primary_color_enabled === true) {
    record = {...record, primary_color_rgba_hex: carbonHex, color_origin: 'carbon-user-display'};
  }
  const color = rgbaHexToColorNumber(record.primary_color_rgba_hex, null);
  if (!Number.isInteger(color)) return null;
  // YRVLの色1は元の色0とは別。特殊Shaderで必要になる情報を捨てずに運ぶ。
  const secondaryColor = record.secondary_color_enabled === true
    ? rgbaHexToColorNumber(record.secondary_color_rgba_hex, null) : null;
  if (record.secondary_color_enabled === true && !Number.isInteger(secondaryColor)) return null;
  return {
    ...route,
    color,
    colorHex: String(record.primary_color_rgba_hex),
    secondaryColor,
    secondaryColorHex: record.secondary_color_enabled === true
      ? String(record.secondary_color_rgba_hex) : null,
    finishCode: Number.isInteger(Number(record.finish_code_raw)) ? Number(record.finish_code_raw) : null,
    // 原本ホイールMatIの既定色（ペイントにホイール記録が無いグループ）かどうか。
    colorOrigin: typeof record.color_origin === 'string' ? record.color_origin : null,
    finishMaterial: wheelPaintFinishMaterialOptions(record),
  };
}

// 参照製品の表示挙動を根拠とする研究限定候補。原本Material-ID/Shader外部入力
// が一致し、RimsLipがC_liveryに存在せず軸別WheelPaint1が明示される場合のみ。
// 通常ViewerのwheelPaintColorForMesh/routeProvenカウントは絶対に変更しない。
function wheelGenericPrimaryColorForMesh(mesh) {
  if (!sourceWheelStandardAutoEnabled || wheelSource !== 'source-verified') return null;
  const groups=renderContract?.wheel_paint_colors?.groups || {};
  const evidence=wheelPaintEvidenceRouteForMaterialId(
    wheelMetadataForMesh(mesh,'lo4_wheel_material_id'),mesh);
  // 材質IDの署名一致済みルートを使い、隠しモードの有効化引数は渡さない。
  const fallback=sourceWheelGenericPrimaryStandardRoute({
    evidenceRoute:evidence,axle:wheelAxleForMesh(mesh),groups,
  });
  if (!fallback) return null;
  const record=groups[fallback.group];
  const color=rgbaHexToColorNumber(record.primary_color_rgba_hex,null);
  if (!Number.isInteger(color)) return null;
  const secondaryColor=record.secondary_color_enabled === true
    ? rgbaHexToColorNumber(record.secondary_color_rgba_hex,null) : null;
  if (record.secondary_color_enabled === true && !Number.isInteger(secondaryColor)) return null;
  const rawFinish=record.finish_code_raw;
  const finishCode=rawFinish !== null && rawFinish !== undefined
    && rawFinish !== '' && Number.isInteger(Number(rawFinish))
    ? Number(rawFinish) : null;
  return {...fallback,color,finishCode,secondaryColor,
    secondaryColorHex:record.secondary_color_enabled === true
      ? String(record.secondary_color_rgba_hex) : null};
}

function wheelPaintMaterialOptions(mesh, profile) {
  const routed = wheelPaintColorForMesh(mesh);
  if (!routed) return null;
  const options = { ...neutralSurfaceMaterialOptions(profile), color: routed.color };
  const finish = routed.finishMaterial;
  if (finish) {
    options.roughness = finish.roughness;
    options.metalness = finish.metalness;
    options.envMapIntensity = finish.envMapIntensity;
    options.clearcoat = finish.clearcoat;
    options.clearcoatRoughness = finish.clearcoatRoughness;
  }
  return {
    options,
    routed,
    materialKeySuffix: finish
      ? `finish:${routed.finishCode}:${finish.materialName}:${finish.roughness}:${finish.metalness}:${finish.clearcoat}:${finish.clearcoatRoughness}:${finish.envMapIntensity}`
      : `finish:${routed.finishCode}:colour-only`,
  };
}

function allowedSlotArray(mask) {
  const allowed = new Float32Array(SECTION_COUNT);
  for (let slot = 0; slot < SECTION_COUNT; slot += 1) {
    allowed[slot] = (mask & (1 << slot)) !== 0 ? 1 : 0;
  }
  return allowed;
}

function meshPartOptionIds(mesh) {
  const values = mesh.userData?.lo4_part_option_ids;
  return Array.isArray(values) ? values.map(Number).filter(Number.isInteger) : [];
}

function partOptionKeyActive(key) {
  const [family, id] = String(key || '').split(':');
  return activePartOptions.get(family) === Number(id);
}

function meshPartVisible(mesh) {
  // 開けている間に隠した部品（開く部品の、位置だけ動く部品・確かめていない支柱。2026-12-07）
  if (mesh.userData?.lo4OpenHidden === true) return false;
  // 部品の選択肢の重ね合わせは選択中だけ表示し、置き換えられた純正の部品は隠す。
  const overlayKey = mesh.userData?.lo4_part_option_overlay;
  if (overlayKey) return partOptionKeyActive(overlayKey);
  const replacedBy = mesh.userData?.lo4_part_option_replaced_by;
  if (Array.isArray(replacedBy) && replacedBy.some(partOptionKeyActive)) return false;
  const optionIds = meshPartOptionIds(mesh);
  if (!optionIds.length) return true;
  const partType = String(mesh.userData?.lo4_part_type || '');
  const selected = selectedPartOptions.get(partType);
  if (Number.isInteger(selected)) return optionIds.includes(selected);
  return mesh.userData?.lo4_stock_part === true;
}

function partTypeLabel(value) {
  return String(value || 'Car part')
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/_/g, ' ');
}

let bodyKitVariantCatalog = [];
// 「車体・部品」の一覧が決まったか（決まる前は、選べる物が無いとは言わず「読み込んだ後に選べます」と出す）
let bodyPartsCatalogReady = false;
let activeBodyKitPartId = null;

// 選んだボディキットの車体の番号（GameDB の CarBodyID）。引けなければキットの番号。
// ボディキットの車輪が、標準の車体より外へ出る量（m、前後の大きいほう）。値が無ければ 0
function bodyKitWheelSpread(item, contract) {
  const variants = contract?.assembly_variants || {};
  const stock = variants[String(contract?.assembly?.car_body_id)]?.wheel_centers;
  const kit = variants[String(item?.car_body_id ?? item?.body_kit_part_id)]?.wheel_centers;
  if (!stock || !kit) return 0;
  return Math.max(...['front_left', 'rear_left'].map(corner => Math.abs(kit[corner]?.[0]) - Math.abs(stock[corner]?.[0]) || 0));
}

function activeCarBodyId() {
  if (!Number.isInteger(activeBodyKitPartId)) return null;
  const variant = bodyKitVariantCatalog.find(item => Number(item.body_kit_part_id) === activeBodyKitPartId);
  const id = variant?.car_body_id;
  return Number.isInteger(id) ? id : activeBodyKitPartId;
}

const WHEEL_CORNERS = Object.freeze(['front_left', 'front_right', 'rear_left', 'rear_right']);
// 車輪を動かす上限（m）。GameDB の値がおかしい車で、車輪が飛ばないようにする
const KIT_WHEEL_SHIFT_LIMIT = Object.freeze([0.3, 0.15, 0.15]);

// ボディキットの標準のタイヤの幅 ÷ 標準の車体のタイヤの幅（前・後）。値が無い・おかしいときは 1（広げない）。
// ホイールの大きさの欄でタイヤの幅を選んだ軸は、選んだ幅で形を作ってあるので広げない（2026-12-06）。
function bodyKitTireScale(corner) {
  const variants = renderContract?.assembly_variants || {};
  const axle = corner.startsWith('front') ? 'front' : 'rear';
  if (Number.isFinite(Number(wheelSizeApplied()[`${axle}_width`]))) return 1;
  const scale = Number(variants[String(activeCarBodyId())]?.body_tire_width_mm?.[axle])
    / Number(variants[String(renderContract?.assembly?.car_body_id)]?.body_tire_width_mm?.[axle]);
  return Number.isFinite(scale) && scale >= 0.5 && scale <= 2 ? scale : 1;
}

// 選んだボディキットの車輪の位置と、車体の GLB の車輪の位置（標準の車体）の差 {角: [x, y, z]}（2026-12-03）。
// 差が無い・GameDB の値が無い・大きすぎるときは null（車輪を動かさない）。
function bodyKitWheelShift() {
  const variants = renderContract?.assembly_variants || {};
  const stock = variants[String(renderContract?.assembly?.car_body_id)]?.wheel_centers;
  const kit = variants[String(activeCarBodyId())]?.wheel_centers;
  if (!stock || !kit || stock === kit) return null;
  const shift = {};
  for (const corner of WHEEL_CORNERS) {
    const delta = [0, 1, 2].map(axis => Number(kit[corner]?.[axis]) - Number(stock[corner]?.[axis]));
    if (!delta.every((value, axis) => Number.isFinite(value) && Math.abs(value) <= KIT_WHEEL_SHIFT_LIMIT[axis])) return null;
    shift[corner] = delta;
  }
  return Object.values(shift).some(delta => delta.some(value => Math.abs(value) > 0.001)) ? shift : null;
}

function activeVehicleAssembly() {
  const base = renderContract?.assembly || {};
  const exact = (renderContract?.assembly_variants || {})[String(activeCarBodyId())];
  if (!exact || exact.car_body_id === base.car_body_id) return base;
  const shift = bodyKitWheelShift();
  // 標準の車輪が GameDB の位置に無い車（取りやめの上限）でも、実際の位置に差を足した値にする
  const centers = {...(base.wheel_centers || {})};
  for (const corner of WHEEL_CORNERS) {
    if (Array.isArray(centers[corner])) centers[corner] = centers[corner].map((value, axis) => Number(value) + (shift?.[corner]?.[axis] || 0));
  }
  return {...exact, wheel_centers: centers};
}

// ホイール・タイヤ・ブレーキを、選んだボディキットの車輪の位置へ動かす。車体の GLB の車輪は標準の車体の位置にあり、
// 動かさないと、張り出したフェンダーの奥に引っ込んで見える。
const KIT_WHEEL_PART_TYPES = new Set(['WheelStyle', 'Tire', 'Brakes']);
function applyBodyKitWheelShift(root) {
  // 前のボディキットで動かした車輪を、元の位置に戻してから動かす（その場でキットを替えるとき。2026-12-08）
  let restored = 0;
  root.traverse(mesh => {
    const base = mesh.userData?.lo4KitWheelBase;
    if (!Array.isArray(base) || base.length !== 3) return;
    mesh.position.fromArray(base[0]);
    mesh.quaternion.fromArray(base[1]);
    mesh.scale.fromArray(base[2]);
    mesh.updateMatrix();
    delete mesh.userData.lo4KitWheelBase;
    mesh.userData.lo4KitWheelShift = false;
    restored += 1;
  });
  if (restored) root.updateMatrixWorld(true);
  const shift = bodyKitWheelShift();
  const centers = renderContract?.assembly?.wheel_centers;
  if (!shift || !centers) return 0;
  root.updateMatrixWorld(true);
  const toRoot = root.matrixWorld.clone().invert();
  const moves = [];
  root.traverse(mesh => {
    if (!mesh.isMesh || mesh.userData?.lo4KitWheelShift || !mesh.geometry) return;
    const partType = String(wheelMetadataForMesh(mesh, 'lo4_part_type') || '');
    if (!KIT_WHEEL_PART_TYPES.has(partType)) return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    const center = mesh.geometry.boundingBox.getCenter(new THREE.Vector3()).applyMatrix4(mesh.matrixWorld).applyMatrix4(toRoot);
    const corner = WHEEL_CORNERS.map(name => [name, Math.hypot(center.x - centers[name][0], center.z - centers[name][2])])
      .sort((a, b) => a[1] - b[1])[0];
    if (corner[1] > 0.6) return;
    moves.push([mesh, corner[0], partType === 'Brakes' ? 1 : bodyKitTireScale(corner[0])]);
  });
  for (const [mesh, corner, scale] of moves) {
    // 根元の座標で、外側の面（車輪の中心の x）を動かさずに幅を広げてから、差だけ動かす。それを部品の親の座標に直す
    const [x, y, z] = centers[corner];
    const [dx, dy, dz] = shift[corner];
    const move = new THREE.Matrix4().makeTranslation(x + dx, y + dy, z + dz)
      .multiply(new THREE.Matrix4().makeScale(scale, 1, 1)).multiply(new THREE.Matrix4().makeTranslation(-x, -y, -z));
    const parent = toRoot.clone().multiply(mesh.parent.matrixWorld);
    mesh.updateMatrix();
    mesh.userData.lo4KitWheelBase = [mesh.position.toArray(), mesh.quaternion.toArray(), mesh.scale.toArray()];
    parent.clone().invert().multiply(move).multiply(parent).multiply(mesh.matrix)
      .decompose(mesh.position, mesh.quaternion, mesh.scale);
    mesh.updateMatrix();
    mesh.userData.lo4KitWheelShift = true;
  }
  root.updateMatrixWorld(true);
  viewerEvent('body-kit-wheels-moved', String(activeBodyKitPartId), {meshes: moves.length, shift});
  return moves.length;
}

function wheelAssemblyDimensions(assembly, name) {
  const exact = assembly?.wheel_dimensions?.[name] || {};
  const tireRadius = Number(exact.tire_radius ?? assembly?.tire_radius);
  const tireWidth = Number(exact.tire_width ?? assembly?.tire_width);
  const rimRadius = Number(exact.rim_radius ?? assembly?.rim_radius);
  return {tireRadius, tireWidth, rimRadius};
}

function validVehicleAssemblyFormat(assembly) {
  return ['lo4fh6_local_vehicle_assembly_v1', 'lo4fh6_local_vehicle_assembly_v2'].includes(String(assembly?.format || ''));
}

// ボディキットの名前（2026-11-28）。GameDB の List_UpgradeCarBody には純正の部品しか無く、キットの名前の文字列も無いので、
// 純正は「標準」、ほかは原本のモデル名の手がかり（ワイド・カスタム）か「キット」に、同じ名前の中の番号を付ける
// （以前は「キット · 3227001」のように部品の番号のままだった。番号はヒントに出す）。
// 2026-12-08：ゲームの言葉が引ける物は、その言葉にする（bodyKitVariantGameLabel）。仮の名前は引けない物だけ。
function bodyKitVariantName(variant) {
  const hint = String(variant?.variant_hint || 'variant');
  return ['stock', 'custom', 'wide'].includes(hint) ? hint : 'variant';
}
// ゲームの言葉の {ja, en} を今の言語で（無ければ空）
function bodyKitGameText(names) {
  return names && typeof names === 'object' ? String(names[getLanguage()] || names.en || names.ja || '') : '';
}
// ボディキットの製造元の名前（ゲームの文字列の表から。GameDB が無ければ空）。
function bodyKitVariantMaker(variant) {
  return bodyKitGameText(variant?.manufacturer);
}
// ゲームの言葉だけで作る名前（引けなければ空）。
// - 部品を 1 種類だけ替える物（CarBody の無い車の交換部品。例：4354 のフロントバンパー）は、
//   「フロントバンパー（Forza Horizon 6）」のように、アップグレードの画面の部品の種類と製造元（2026-12-08）。
//   製造元が無ければ部品の種類だけ。言葉はブリッジが GameDB とゲームの文字列の表から引く（part_type_name・part_manufacturer）。
// - 製造元が分かるキットは「ボディキット（Rocket Bunny）」（2026-12-03）。
function bodyKitVariantGameLabel(variant) {
  if (bodyKitVariantName(variant) === 'stock') return '';
  const part = bodyKitGameText(variant?.part_type_name);
  if (part) {
    const partMaker = bodyKitGameText(variant?.part_manufacturer);
    return partMaker ? t('part.option_maker', {level: part, maker: partMaker}) : part;
  }
  const maker = bodyKitVariantMaker(variant);
  return maker ? t('part.option_maker', {level: t('body_kit.game'), maker}) : '';
}
function bodyKitVariantLabel(variant, catalog = bodyKitVariantCatalog) {
  const name = bodyKitVariantName(variant);
  // ゲームの言葉の名前は、同じ名前の 2 つ目から番号を付ける
  const game = bodyKitVariantGameLabel(variant);
  if (game) {
    const same = catalog.filter(item => bodyKitVariantGameLabel(item) === game);
    return same.indexOf(variant) > 0 ? `${game} ${same.indexOf(variant) + 1}` : game;
  }
  const label = t(`body_kit.${name}`);
  if (name === 'stock') return label;
  // 仮の名前（キット・ワイド・カスタム）の番号は、ゲームの言葉の名前が付かなかった物の中で数える
  const same = catalog.filter(item => bodyKitVariantName(item) === name && !bodyKitVariantGameLabel(item));
  if (name !== 'variant' && same.length <= 1) return label;
  return `${label} ${Math.max(1, same.indexOf(variant) + 1)}`;
}

function updateBodyKitControl() {
  bodyKitSelect.replaceChildren();
  for (const variant of bodyKitVariantCatalog) {
    const option = document.createElement('option');
    option.value = String(variant.body_kit_part_id);
    option.textContent = bodyKitVariantLabel(variant);
    if (Number.isInteger(Number(variant?.body_kit_part_id))) option.title = `${t('toolbar.body_kit')} ${variant.body_kit_part_id}`;
    bodyKitSelect.append(option);
  }
  if (Number.isInteger(activeBodyKitPartId)) bodyKitSelect.value = String(activeBodyKitPartId);
  // 長い名前（「シャーシ補強/ロールケージ（Aston Martin）」等）は閉じた選択で切れるので、選んでいる名前をヒントにも出す（2026-12-08）
  bodyKitSelect.title = bodyKitSelect.selectedOptions[0]?.textContent || '';
  bodyKitControl.classList.toggle('hidden', bodyKitVariantCatalog.length <= 1);
  updateBodyPartsEmptyNotice();
}

// 「車体・部品」の中が空のときの知らせ（2026-12-01）。選べるボディキットが 1 つ以下で、部品の一覧も無い車
// （例：Car 3554）では、メニューを開くと何も無く壊れて見えたので、選べる物が無いと文で知らせる。
function updateBodyPartsEmptyNotice() {
  if (!bodyPartsEmptyNotice) return;
  const empty = bodyKitControl.classList.contains('hidden')
    && (!partOptionControls || partOptionControls.classList.contains('hidden'))
    && (!wheelSizeControls || wheelSizeControls.classList.contains('hidden'))
    && (!openPartsControls || openPartsControls.classList.contains('hidden'));
  const key = bodyPartsCatalogReady ? 'toolbar.body_parts_none' : 'toolbar.body_parts_loading';
  bodyPartsEmptyNotice.dataset.i18n = key;
  bodyPartsEmptyNotice.textContent = t(key);
  bodyPartsEmptyNotice.classList.toggle('hidden', !empty);
}

// ボディキット（body_kit_part_id）で選べる部品の一覧。ボディキットごとの一覧（catalogs_by_body_kit）に無ければ、
// 準備した車体の一覧（catalog）を使う（ボディキットが 1 つの車・以前のサーバー）。
function partOptionCatalogForBodyKit(partOptions, bodyKitPartId) {
  const byBodyKit = partOptions?.catalogs_by_body_kit;
  if (Number.isInteger(bodyKitPartId) && byBodyKit && typeof byBodyKit === 'object'
      && Array.isArray(byBodyKit[String(bodyKitPartId)])) {
    return byBodyKit[String(bodyKitPartId)];
  }
  return Array.isArray(partOptions?.catalog) ? partOptions.catalog : [];
}

function parsePartOptionsParam(value) {
  const selected = new Map();
  for (const item of String(value || '').split(',')) {
    const match = /^([A-Za-z]{1,32}):(\d{1,12})$/.exec(item.trim());
    if (match) selected.set(match[1], Number(match[2]));
  }
  return selected;
}

// 製造元の名前（ブリッジが GameDB とゲームの文字列の表から加えたもの。無ければ空）。
function partOptionMaker(option) {
  if (option.is_stock || !option.manufacturer || typeof option.manufacturer !== 'object') return '';
  const name = option.manufacturer[getLanguage()] || option.manufacturer.en || option.manufacturer.ja;
  return typeof name === 'string' ? name : '';
}

// 表示名は「段階（製造元）」。段階と製造元が同じ選択肢が複数あれば、2 つ目から番号を付ける。
function partOptionLabel(option, sameLabelIndex) {
  const key = `part.level${option.level}`;
  const level = option.is_stock ? t('part.level0')
    : (t(key) !== key ? t(key) : `${t('part.level_other')} ${option.level}`);
  const maker = partOptionMaker(option);
  const label = maker ? t('part.option_maker', { level, maker }) : level;
  return sameLabelIndex > 0 ? `${label} ${sameLabelIndex + 1}` : label;
}

function updatePartOptionControls() {
  if (!partOptionControls) return;
  partOptionControls.replaceChildren();
  for (const entry of partOptionCatalog) {
    const label = document.createElement('label');
    label.className = 'setting-control';
    const caption = document.createElement('span');
    caption.textContent = t(`part.${entry.family}`);
    const select = document.createElement('select');
    select.dataset.family = entry.family;
    select.setAttribute('aria-label', entry.family);
    const labelCounts = new Map();
    for (const option of entry.options) {
      const labelKey = option.is_stock ? 'stock' : `${option.level}|${partOptionMaker(option)}`;
      const index = labelCounts.get(labelKey) || 0;
      labelCounts.set(labelKey, index + 1);
      const element = document.createElement('option');
      element.value = String(option.id);
      element.textContent = partOptionLabel(option, index);
      element.title = String(option.id);
      select.append(element);
    }
    const stock = entry.options.find(option => option.is_stock);
    select.value = String(activePartOptions.get(entry.family) ?? stock?.id ?? '');
    select.addEventListener('change', changePartOption);
    label.append(caption, select);
    partOptionControls.append(label);
  }
  partOptionControls.classList.toggle('hidden', partOptionCatalog.length === 0);
  updateBodyPartsEmptyNotice();
}

// ---- ホイールの大きさ（前後のリムの径・タイヤの幅。2026-12-06） ----
// 選べる値は準備が GameDB の表から読んで目録（render_contract.wheel_size）に入れる。原本の車のファイルには選べる値が
// 無いので、GameDB を使わない・この車が入っていないときは選べない（値を推し量らない）。タイヤの外径は標準のまま。
// 選び直すと Python がその大きさで準備し直し（ホイールの形の Morph とタイヤの段）、ページは読み直す。
const WHEEL_SIZE_KEYS = Object.freeze(['front_rim', 'rear_rim', 'front_width', 'rear_width']);
let wheelSizeSwitching = false;

function wheelSizeApplied() {
  const applied = renderContract?.wheel_size?.applied;
  return applied && typeof applied === 'object' ? applied : {};
}

// 欄の 1 つの選択肢 [{value, label}]。value の空は標準（選ばない）。
function wheelSizeChoiceList(key) {
  const block = renderContract?.wheel_size || {};
  const options = block.options || {};
  const [axle, kind] = key.split('_');
  let values = [];
  let stock = NaN;
  if (kind === 'rim') {
    values = Array.isArray(options.rim_in?.[axle]) ? options.rim_in[axle] : [];
    stock = Number(options.stock_rim_in?.[axle]);
  } else {
    // タイヤの幅はボディキット（車体）ごと。今のキットの車体の値（無ければ準備した車体の値）
    const byBody = options.width_mm_by_body || {};
    const body = byBody[String(activeCarBodyId())] || byBody[String(renderContract?.assembly?.car_body_id)] || {};
    values = Array.isArray(body[axle]) ? body[axle] : [];
    stock = Number(body.stock?.[axle]);
  }
  const unit = value => t(kind === 'rim' ? 'wheel_size.inch' : 'wheel_size.mm', {value});
  const list = [{value: '', label: t('wheel_size.stock', {value: Number.isFinite(stock) ? unit(stock) : '-'})}];
  for (const value of values.map(Number).filter(Number.isFinite)) {
    if (value !== stock) list.push({value: String(value), label: unit(value)});
  }
  const applied = Number(wheelSizeApplied()[key]);
  if (Number.isFinite(applied) && !list.some(item => item.value === String(applied))) {
    // 準備で使った値が、今のボディキットの選択肢に無い（キットを替えた後）。今の値として出す
    list.push({value: String(applied), label: t('wheel_size.current', {value: unit(applied)})});
  }
  return list;
}

// 大きさを選び直せる口：Viewer の窓なら Python の口、並べる窓の片側なら親のページ（compare.js）
function wheelSizeRebuildAvailable() {
  try {
    return typeof window.pywebview?.api?.set_wheel_sizes === 'function' || sideBySide;
  } catch (_error) {
    return sideBySide;
  }
}
// Python の口の注入は非同期なので、届いた知らせで欄を作り直す（「Viewerを終了」と同じ）
for (const target of [window, document]) {
  target.addEventListener('pywebviewready', () => {
    if (renderContract?.wheel_size) updateWheelSizeControls();
  });
}

function updateWheelSizeControls() {
  if (!wheelSizeControls || !wheelSizeNote) return;
  wheelSizeControls.replaceChildren();
  const block = renderContract?.wheel_size;
  let note = '';
  if (!block || typeof block !== 'object') {
    wheelSizeControls.classList.add('hidden');
  } else if (block.selectable !== true) {
    wheelSizeControls.classList.add('hidden');
    note = wheelSizeUnavailableNote(block.unavailable_reason);
  } else {
    const usable = wheelSizeRebuildAvailable();
    if (!usable) note = 'wheel_size.window_only';
    const applied = wheelSizeApplied();
    for (const key of WHEEL_SIZE_KEYS) {
      const list = wheelSizeChoiceList(key);
      const label = document.createElement('label');
      label.className = 'setting-control';
      label.title = t('wheel_size.title');
      const caption = document.createElement('span');
      caption.textContent = t(`wheel_size.${key}`);
      const select = document.createElement('select');
      select.dataset.wheelSize = key;
      select.setAttribute('aria-label', key);
      for (const item of list) {
        const element = document.createElement('option');
        element.value = item.value;
        element.textContent = item.label;
        select.append(element);
      }
      const current = Number(applied[key]);
      select.value = Number.isFinite(current) ? String(current) : '';
      select.disabled = !usable || wheelSizeSwitching || list.length <= 1;
      select.addEventListener('change', changeWheelSize);
      label.append(caption, select);
      wheelSizeControls.append(label);
    }
    wheelSizeControls.classList.remove('hidden');
  }
  wheelSizeNote.textContent = note ? t(note) : '';
  wheelSizeNote.classList.toggle('hidden', !note);
  updateBodyPartsEmptyNotice();
}

// ホイールの大きさを選べない理由の文（2026-12-07）。目録の理由（no-gamedb は、GameDB が無いときと、推し量った車輪の
// 小さな表で開いたときの両方）と、ブリッジが URL に付けた GameDB の様子（gamedb・gamedb-setting）から決める
function wheelSizeUnavailableNote(reason) {
  const gamedb = String(viewerParams.get('gamedb') || '');
  // GameDB はあるが、この車が入っていない（no-car・estimated-car）
  if (gamedbCarMissing || gamedb === 'estimated-car' || reason === 'car-not-in-gamedb') return 'wheel_size.car_not_in_gamedb';
  if (reason === 'no-gamedb' || gamedb === 'missing' || gamedb === 'estimated') {
    return viewerParams.get('gamedb-setting') === 'off' ? 'wheel_size.gamedb_off' : 'wheel_size.no_gamedb';
  }
  // GameDB にこの車はあるが、選べる大きさの行が無い
  if (reason === 'no-gamedb-rows') return 'wheel_size.no_rows';
  return 'wheel_size.no_car';
}

// 欄の今の選択を、Python へ渡す文字列（例 front_rim:18,rear_width:245。標準の欄は書かない）にする
function wheelSizeSelectionValue() {
  const parts = [];
  for (const select of wheelSizeControls?.querySelectorAll('select[data-wheel-size]') || []) {
    if (select.value) parts.push([select.dataset.wheelSize, select.value]);
  }
  parts.sort((a, b) => WHEEL_SIZE_KEYS.indexOf(a[0]) - WHEEL_SIZE_KEYS.indexOf(b[0]));
  return parts.map(([key, value]) => `${key}:${value}`).join(',');
}

// 並べる窓の片側：親のページ（compare.js）に頼み、返事を待つ
function requestWheelSizesFromCompare(value) {
  return new Promise(resolve => {
    const id = `${Date.now()}-${Math.random()}`;
    const listener = event => {
      if (event.source !== window.parent || event.data?.lo4fh6WheelSizesResult?.id !== id) return;
      window.removeEventListener('message', listener);
      resolve(event.data.lo4fh6WheelSizesResult.result || {ok: false, error: 'no-result'});
    };
    window.addEventListener('message', listener);
    window.parent.postMessage({lo4fh6WheelSizes: {id, value}}, '*');
  });
}

async function changeWheelSize() {
  if (wheelSizeSwitching) return;
  const value = wheelSizeSelectionValue();
  const previous = String(renderContract?.wheel_size?.applied_text || '');
  if (value === previous) return;
  wheelSizeSwitching = true;
  wheelSizeControls?.querySelectorAll('select').forEach(item => { item.disabled = true; });
  viewerEvent('wheel-size-change', value || 'stock', {previous: previous || 'stock'});
  setStatus(t('status.wheel_size_rebuild'));
  try {
    const api = window.pywebview?.api;
    const result = api?.set_wheel_sizes ? await api.set_wheel_sizes(value)
      : await requestWheelSizesFromCompare(value);
    if (!result?.ok) throw new Error(String(result?.error || 'unknown error'));
    viewerEvent('wheel-size-ready', value || 'stock', {reload: result.reload === true});
    if (result.reload) {
      saveViewerReloadState();
      window.location.reload();
      return;
    }
    setStatus('');
  } catch (error) {
    viewerEvent('wheel-size-failed', value || 'stock', {message: String(error?.message || error)});
    setStatus(t('error.wheel_size_rebuild', {message: developerDetailText(error?.message || String(error))}), true);
  } finally {
    wheelSizeSwitching = false;
    updateWheelSizeControls();
  }
}

function partOptionsParamValue(selected) {
  return [...selected].map(([name, id]) => `${name}:${id}`).join(',');
}

// 「車体・部品」の選択の引き継ぎ（2026-11-30）。ペイント（C_livery）はボディキット・部品を持たない（FH6 でもペイントを
// 当てて部品は変わらない）ので、同じ車種の次のペイントでは、窓で選んでいた選択をそのまま使う。
// ページは、選択が決まったとき（読み込みの後・部品を変えた後）に今の選択を Python へ知らせ、Python は次の件が同じ
// Car ID のときだけ、それを URL（body-kit・parts）に付けて渡す。一覧に無い選択は既定に戻す（loadPackage）。
// 今の車の番号（無ければ 0）
function currentCarId() {
  return Number(currentManifest?.livery?.target_car_id ?? renderContract?.car_id) || 0;
}

function bodyPartsSelection() {
  return {
    car_id: currentCarId(),
    body_kit: bodyKitExplicitlySelected && Number.isInteger(activeBodyKitPartId) ? activeBodyKitPartId : null,
    parts: partOptionsParamValue(activePartOptions),
  };
}

function reportBodyPartsSelection() {
  try {
    const api = window.pywebview?.api;
    if (api?.report_body_parts_selection) {
      void Promise.resolve(api.report_body_parts_selection(bodyPartsSelection())).catch(() => false);
    }
  } catch (_error) {
    // 知らせられなくても表示は続ける（次のペイントは既定の選択で開く）
  }
}

// URL の body-kit・parts を、実際に使う選択に合わせる（一覧に無い引き継ぎを外す。選んでいない URL は変えない）。
function syncBodyPartsUrl(bodyKitFound) {
  if (viewerParams.has('body-kit') && !bodyKitFound) {
    replaceViewerParam('body-kit', '', '');
    viewerParams.delete('body-kit');
    viewerEvent('body-parts-carry-dropped', 'body-kit', {requested: requestedBodyKitPartId});
  }
  const parts = partOptionsParamValue(activePartOptions);
  if (viewerParams.has('parts') && viewerParams.get('parts') !== parts) {
    replaceViewerParam('parts', parts, '');
    viewerParams.delete('parts');
    if (parts) viewerParams.set('parts', parts);
    viewerEvent('body-parts-carry-dropped', 'parts', {requested: partOptionsParamValue(requestedPartOptions), kept: parts});
  }
}

async function changePartOption(event) {
  const select = event.target;
  const family = select?.dataset?.family;
  const entry = partOptionCatalog.find(item => item.family === family);
  const option = entry?.options.find(item => String(item.id) === select.value);
  if (!entry || !option) return;
  const next = new Map(activePartOptions);
  if (option.is_stock) next.delete(family); else next.set(family, option.id);
  if (!modelReady || !variantSourceModel || partOptionSwitching) {
    // モデルの準備前は従来どおり読み直す。
    saveViewerReloadState();
    const url = new URL(window.location.href);
    const value = partOptionsParamValue(next);
    if (value) url.searchParams.set('parts', value); else url.searchParams.delete('parts');
    viewerEvent('part-option-change', '', {family, optionId: option.id, reload: true});
    window.location.replace(url.toString());
    return;
  }
  const key = `${family}:${option.id}`;
  const previous = activePartOptions;
  const started = performance.now();
  partOptionSwitching = true;
  partOptionControls?.querySelectorAll('select').forEach(item => { item.disabled = true; });
  try {
    let rebuilt = false;
    if (!option.is_stock && !loadedPartOptionKeys.has(key)) {
      const [overlay] = await loadPartOptionOverlays(new Map([[family, option.id]]));
      if (!overlay) throw new Error(`Part option ${key} is unavailable.`);
      mergePartOptionBodyTrim([overlay]);
      await preloadSourceBodyTrimTextures();
      activePartOptions = next;
      applyPartOptionOverlays(variantSourceModel, [overlay]);
      rebuildMaterialVariants();
      rebuilt = true;
    } else {
      activePartOptions = next;
      refreshAllPartVisibility();
    }
    const value = partOptionsParamValue(next);
    replaceViewerParam('parts', value || '', '');
    viewerParams.delete('parts');
    if (value) viewerParams.set('parts', value);
    reportBodyPartsSelection();
    viewerEvent('part-option-switched', `${key} ${Math.round(performance.now() - started)}ms${rebuilt ? ' rebuilt' : ''}`,
      {family, optionId: option.id, rebuilt});
  } catch (error) {
    activePartOptions = previous;
    select.value = String(previous.get(family) ?? entry.options.find(item => item.is_stock)?.id ?? '');
    viewerEvent('part-option-failed', key, {message: String(error?.message || error)});
  } finally {
    partOptionSwitching = false;
    partOptionControls?.querySelectorAll('select').forEach(item => { item.disabled = false; });
    requestRender();
  }
}

// 部品の表示・非表示とホイールの表示を、全ての材質の複製へ反映する。
function refreshAllPartVisibility() {
  for (const root of variantRoots.values()) {
    root.traverse(child => {
      if (!child.isMesh) return;
      child.visible = child.userData.lo4_base_visible !== false && meshPartVisible(child);
    });
  }
  for (const group of inspectionWheelGroups.values()) group.visible = wheelsVisible;
  if (wheelSource === 'stock' || wheelSource === 'source-verified') {
    for (const root of variantRoots.values()) setStockWheelAssetVisibility(root, wheelsVisible);
  }
  if (wheelTireInspectionScope) {
    for (const root of variantRoots.values()) isolateFinalWheelTireScene(root, wheelTireInspectionScope);
  }
  requestRender();
}

// 元のモデルに部品を加えた後、材質の複製だけを作り直す（GLB・Texture・ペイントは読み直さない）。
function rebuildMaterialVariants() {
  const materials = new Set();
  for (const root of variantRoots.values()) {
    scene.remove(root);
    root.traverse(child => {
      if (!child.isMesh) return;
      for (const material of Array.isArray(child.material) ? child.material : [child.material]) {
        if (material) materials.add(material);
      }
    });
  }
  // Textureは共有なので破棄しない。材質だけ破棄する（使われていれば描画時に作り直される）。
  for (const material of materials) material.dispose?.();
  paintMaterials = [];
  glassMaterials = [];
  variantRoots = new Map();
  variantPaintMaterials = new Map();
  variantGlassMaterials = new Map();
  inspectionWheelGroups = new Map();
  stockWheelAssetInventories = new Map();
  variantSourceModel.traverse(child => {
    if (!child.isMesh) return;
    const category = meshCategory(child);
    child.userData.lo4_base_visible = category !== 'hidden';
    child.visible = child.userData.lo4_base_visible && meshPartVisible(child);
  });
  variantSourceModel.updateMatrixWorld(true);
  variantSourceProjectionBounds = calculateProjectionBounds(variantSourceModel, renderContract);
  ensureVariantRoot('physical');
  if (!wheelTireInspectionScope) ensureVariantRoot(materialMode);
  model = variantRoots.get('physical') || variantRoots.get(materialMode) || null;
  model?.updateMatrixWorld(true);
  setVariantVisibility(materialMode);
  refreshAllPartVisibility();
}

// 選んだ部品の選択肢の重ね合わせのGLBと情報（置き換える純正の部品・部品の色）を読む。
// 初めての選択肢はサーバーが変換する（1 つ 1 秒未満）。失敗した選択肢は表示せず、理由を記録して続ける。
function loadPartOptionOverlays(selected, signal) {
  return Promise.all([...selected].map(([family, id]) => Promise.all([
    fetch(`./api/local-part-option-mesh/${family}/${id}`, {signal}).then(response => {
      if (!response.ok) throw new Error(`Part option ${family}:${id} load failed (${response.status}).`);
      return response.arrayBuffer();
    }).then(buffer => newGltfLoader().parseAsync(buffer, '').then(adaptFirstpartyChassisMetadata)),
    fetch(`./api/local-part-option-meta/${family}/${id}`, {signal}).then(response => (response.ok ? response.json() : null)),
  ]).then(([item, meta]) => {
    item.scene.name = `part option ${family} ${id}`;
    item.scene.traverse(child => { child.userData.lo4_part_option_overlay = `${family}:${id}`; });
    trackObjectResources(item.scene);
    return {family, id, item, meta};
  }).catch(error => {
    if (viewerDisposed || signal?.aborted) throw error;
    viewerEvent('part-option-failed', `${family}:${id}`, {message: String(error?.message || error)});
    return null;
  })));
}

// Carbin の材質の上書きが置き場所ごとに違う部品（同じ MatI の SHA を、上書きのある置き場所と無い置き場所が共有する。
// 2026-12-06）：部品の色の記録の placement_material_overrides の置き場所の識別と材質名が合うメッシュの、記録を引く鍵
// （lo4fh6_original_material_sha256）を、上書きの記録の鍵に差し替える。元の鍵は placementSourceMaterialSha256 に残し、
// 何度呼んでも同じ結果にする（段階の表示で場面を作り直すとき）。
function applyPlacementMaterialOverrides(root) {
  const proof = renderContract?.body_trim_colors;
  const rows = Array.isArray(proof?.placement_material_overrides) ? proof.placement_material_overrides : [];
  if (!rows.length || !proof?.groups) return 0;
  const table = new Map();
  for (const row of rows) {
    const group = String(row?.group || '').toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(group) || !proof.groups[group]) continue;
    table.set(`${row.instance_identity}\n${String(row.material_name || '').toLowerCase()}\n${String(row.material_sha256 || '').toLowerCase()}`, group);
  }
  let applied = 0;
  root?.traverse?.(mesh => {
    if (!mesh.isMesh) return;
    const data = mesh.userData || {};
    const source = String(data.placementSourceMaterialSha256 || data.lo4fh6_original_material_sha256
      || mesh.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(source)) return;
    let identity = data.lo4fh6_instance_identity;
    let material = data.lo4fh6_material_name;
    for (let node = mesh.parent, depth = 0; node && depth < 2 && (!identity || !material); node = node.parent, depth++) {
      identity = identity || node.userData?.lo4fh6_instance_identity;
      material = material || node.userData?.lo4fh6_material_name;
    }
    const group = table.get(`${identity || ''}\n${String(material || '').toLowerCase()}\n${source}`);
    if (!group) return;
    mesh.userData.placementSourceMaterialSha256 = source;
    mesh.userData.lo4fh6_original_material_sha256 = group;
    applied += 1;
  });
  return applied;
}

// 重ね合わせの部品の材質の色（部品の色付け）を契約の表へ加える（車体の分は上書きしない）。
function mergePartOptionBodyTrim(overlays) {
  const proof = renderContract?.body_trim_colors;
  if (!proof?.groups) return;
  for (const overlay of overlays || []) {
    for (const [sha, record] of Object.entries(overlay?.meta?.body_trim_groups || {})) {
      if (!(sha in proof.groups)) proof.groups[sha] = record;
    }
  }
}

// 置き換える純正の部品に印を付け（取り除かない）、重ね合わせの部品を加える。表示は meshPartVisible で決める。
function applyPartOptionOverlays(root, overlays) {
  for (const overlay of overlays || []) {
    if (!overlay?.item?.scene) continue;
    const info = overlay.meta?.overlay || overlay.item.scene.userData?.lo4fh6_part_option_overlay || {};
    const replaced = new Set(Array.isArray(info.replaced_instance_identities) ? info.replaced_instance_identities : []);
    const key = `${overlay.family}:${overlay.id}`;
    let replacedMeshes = 0;
    root.traverse(child => {
      if (!child.isMesh || child.userData?.lo4_part_option_overlay
          || !replaced.has(String(child.userData?.lo4_instance_identity || ''))) return;
      const marks = Array.isArray(child.userData.lo4_part_option_replaced_by) ? child.userData.lo4_part_option_replaced_by : [];
      if (!marks.includes(key)) child.userData.lo4_part_option_replaced_by = [...marks, key];
      replacedMeshes += 1;
    });
    root.add(overlay.item.scene);
    loadedPartOptionKeys.add(key);
    viewerEvent('part-option-added', key, {replacedMeshes, replacedInstances: replaced.size});
  }
}

// 重ね合わせの部品は、車体の監査に無い塗装の結び付けなら車体の地の色で描く（表示を止めない）。
// 車体の部品は従来どおり、対応しない結び付けを例外で止める。
function partOptionSafeFinish(child, resolve) {
  if (!child.userData?.lo4_part_option_overlay) return resolve();
  try {
    return resolve();
  } catch {
    return null;
  }
}

// ボディキットの重ね合わせの GLB と、キットだけにある部品の色・灯の光り（2026-12-05）を読む。重ね合わせが無いキット
// （標準・外すだけのキット）は null。後回しにしたキット（overlay_deferred）は、サーバーがここで初めて作る。
function loadBodyKitOverlay(variant, signal) {
  if (!variant?.mesh_available || !variant.endpoint) return Promise.resolve(null);
  return fetch(`./${variant.endpoint}`, {signal}).then(response => {
    if (!response.ok) throw new Error(`Body-kit overlay load failed (${response.status}).`);
    return response.arrayBuffer();
  }).then(buffer => {
    if (viewerDisposed) throw new Error('Viewer closed.');
    return newGltfLoader().parseAsync(buffer, '').then(adaptFirstpartyChassisMetadata);
  }).then(item => {
    item.scene.name = `body-kit overlay ${variant.body_kit_part_id || ''}`.trim();
    item.scene.userData.lo4_body_kit_overlay = true;
    trackObjectResources(item.scene);
    // 読めなくてもキットは描く
    const meta = String(variant.endpoint).replace('api/local-body-kit-mesh/', 'api/local-body-kit-meta/');
    return meta === variant.endpoint ? item
      : fetch(`./${meta}`, {signal}).then(response => (response.ok ? response.json() : null))
        .catch(() => null).then(info => { item.bodyKitMeta = info; return item; });
  });
}

// ボディキットの切り替え（2026-12-08）。ほかの部品（changePartOption）と同じく、重ね合わせをその場で読んで差し替え、
// 暗転もページの読み直しもしない。読み込みが 0.5 秒を超えたとき・サーバーで作るときだけ、隅に短い文を出す。
// 読み込んだ重ね合わせはページの中で覚え（loadedBodyKitOverlays）、戻すときは読み直さない。
// 読み直しと同じ組み立て（標準の部品を外す・重ね合わせを足す・車輪を動かす・部品の一覧）を、元のモデル
// （variantSourceModel）に行い、材質の複製だけを作り直す。開け閉めは閉じた姿勢に戻す。
const loadedBodyKitOverlays = new Map();
let bodyKitPartOptionsRuntime = null;
let bodyKitSwitching = false;
const BODY_KIT_STATUS_DELAY_MS = 500;

// その場で替えられないときの理由（今までどおり読み直す）。替えられるなら空
function bodyKitReloadReason(variant) {
  if (!variant) return 'unknown-kit';
  if (!modelReady || !variantSourceModel) return 'not-ready';
  if (progressivePending()) return 'progressive';
  if (wheelTireInspectionScope) return 'wheel-tire-scope';
  if (partOptionSwitching || bodyKitSwitching) return 'busy';
  return '';
}

// 読み直しと同じく URL の部品の選択（part-selection）を外し、目録の選択（無ければ空）で GLB の部品を選び直す
// （ブリッジは準備した選択を URL に付ける。読み直しはそれを外すので、その場の切り替えも同じにする）
function dropPartSelectionParamLikeReload() {
  if (!viewerParams.has('part-selection')) return;
  replaceViewerParam('part-selection', '', '');
  viewerParams.delete('part-selection');
  const manifest = currentManifest?.inspection_runtime?.requested_part_selection;
  requestedPartSelection = manifest && typeof manifest === 'object' && Object.keys(manifest).length
    ? new Map(Object.entries(manifest).map(([partType, value]) => [String(partType), Number(value)])
      .filter(([partType, value]) => partType && Number.isInteger(value)))
    : new Map();
  preparePartControls(variantSourceModel?.userData?.lo4_part_options);
}

function reloadForBodyKit(partId, reason) {
  saveViewerReloadState();
  const url = new URL(window.location.href);
  url.searchParams.set('body-kit', String(partId));
  url.searchParams.delete('part-selection');
  viewerEvent('body-kit-change', '', {bodyKitPartId: partId, playerSaveStateResolved: false, reload: true, reason});
  window.location.replace(url.toString());
}

// 元のモデルを、選んだボディキットの組み立てにする（読み込みのときと同じ順）
async function applyBodyKitToSource(root, variant, overlay) {
  for (const child of [...root.children]) {
    if (child.userData?.lo4_body_kit_overlay) root.remove(child);
  }
  const restored = restoreBodyKitReplacedMeshes(root);
  if (restored) {
    // 読み込みのときに外していた部品は、部品の陰の画像の uv2 をまだ写していない
    trackObjectResources(root);
    await preparePartAo(root).catch(() => null);
  }
  const removedEntries = Array.isArray(variant.removed_entries) ? variant.removed_entries : [];
  const removedCount = removeBodyKitReplacedMeshes(root, removedEntries);
  if (removedCount) viewerEvent('body-kit-baseline-removed', String(removedCount), {removed_entries: removedEntries});
  if (overlay?.scene) {
    root.add(overlay.scene);
    viewerEvent('body-kit-overlay-added', String(variant.body_kit_part_id || ''), {
      added_entries: variant.added_entries || [], removed_entries: removedEntries,
      player_save_state_resolved: variant.player_save_state_resolved === true, inPlace: true,
    });
  }
  applyBodyKitWheelShift(root);
  applyPlacementMaterialOverrides(root);
  return {restored, removedCount};
}

// 車の箱・床・陰・初めの視点（ダブルクリックで戻る所）を、今の部品に合わせる。今の視点は動かさない
function refreshModelFrameAfterBodyKit() {
  model?.updateMatrixWorld(true);
  if (!model) return;
  modelBounds = stableInspectionBounds(model);
  cameraFrameBounds = visibleCarCameraBounds(model, modelBounds);
  floor.position.y = inspectionFloorY(activeVehicleAssembly(), modelBounds.min.y) - 0.018;
  contactShadowCatcher.position.y = floor.position.y + 0.0025;
  configureGroundShadow(modelBounds);
  if (driverViewState) return;  // 運転席のときは refreshDriverViewAfterModelChange が合わせ直す
  const pose = {position: camera.position.clone(), quaternion: camera.quaternion.clone(), up: camera.up.clone(),
    target: controls.target.clone()};
  frameModel(cameraFrameBounds || modelBounds);
  camera.position.copy(pose.position);
  camera.quaternion.copy(pose.quaternion);
  camera.up.copy(pose.up);
  controls.target.copy(pose.target);
  controls.update();
}

async function changeBodyKit() {
  const partId = Number(bodyKitSelect.value);
  if (!Number.isInteger(partId) || partId === activeBodyKitPartId) return;
  const variant = bodyKitVariantCatalog.find(item => Number(item.body_kit_part_id) === partId) || null;
  const reason = bodyKitReloadReason(variant);
  if (reason) {
    reloadForBodyKit(partId, reason);
    return;
  }
  const previousId = activeBodyKitPartId;
  const started = performance.now();
  const cached = loadedBodyKitOverlays.has(partId);
  bodyKitSwitching = true;
  bodyKitSelect.disabled = true;
  partOptionControls?.querySelectorAll('select').forEach(item => { item.disabled = true; });
  let statusShown = false;
  const showStatus = () => {
    if (!bodyKitSwitching) return;
    statusShown = true;
    setStatus(t('status.body_kit_preparing'));
  };
  // サーバーで作るキット（初めて選ぶ後回しのキット）はすぐ、ほかは 0.5 秒を超えたら文を出す
  const timer = !cached && variant.overlay_deferred === true ? (showStatus(), null)
    : setTimeout(showStatus, BODY_KIT_STATUS_DELAY_MS);
  let changed = false;
  try {
    const overlay = cached ? loadedBodyKitOverlays.get(partId) : await loadBodyKitOverlay(variant, loadAbort.signal);
    if (viewerDisposed) return;
    loadedBodyKitOverlays.set(partId, overlay);
    mergePartOptionBodyTrim([{meta: overlay?.bodyKitMeta}]);
    await preloadSourceBodyTrimTextures();
    if (viewerDisposed) return;
    // ここから元のモデルを変える（失敗したら読み直して、確かな姿に戻す）
    changed = true;
    closeOpenPartsNow();
    activeBodyKitPartId = partId;
    const {restored, removedCount} = await applyBodyKitToSource(variantSourceModel, variant, overlay);
    if (viewerDisposed) return;
    dropPartSelectionParamLikeReload();
    // 選んだキットの部品の一覧。前に選んでいた部品が新しい一覧に無ければ標準に戻す（読み込みのときと同じ）
    partOptionCatalog = partOptionCatalogForBodyKit(bodyKitPartOptionsRuntime, partId);
    activePartOptions = new Map([...activePartOptions].filter(([family, id]) => partOptionCatalog.some(
      entry => entry.family === family && entry.options.some(option => option.id === id && !option.is_stock))));
    carbonUvAttributeSummary = summarizeCarbonUvAttributes(variantSourceModel);
    rebuildMaterialVariants();
    refreshModelFrameAfterBodyKit();
    // URL と引き継ぎ（同じ車の次のペイントで、このキットを使う）
    bodyKitExplicitlySelected = true;
    requestedBodyKitPartId = partId;
    viewerParams.set('body-kit', String(partId));
    replaceViewerParam('body-kit', String(partId), '');
    const parts = partOptionsParamValue(activePartOptions);
    replaceViewerParam('parts', parts, '');
    viewerParams.delete('parts');
    if (parts) viewerParams.set('parts', parts);
    updateBodyKitControl();
    updateAssemblyInfo();
    updatePartOptionControls();
    updateWheelSizeControls();
    updateOpenPartsControls();
    reportBodyPartsSelection();
    refreshDriverViewAfterModelChange();
    viewerEvent('body-kit-switched', `${partId} ${Math.round(performance.now() - started)}ms`, {
      bodyKitPartId: partId, previous: previousId, inPlace: true, cached, statusShown, restored, removed: removedCount,
      parts, playerSaveStateResolved: false});
  } catch (error) {
    if (viewerDisposed || loadAbort.signal.aborted) return;
    viewerEvent('body-kit-switch-failed', String(partId), {message: String(error?.message || error), changed});
    // 読み込みの前の失敗も後の失敗も、今までどおりの読み直しで開く（失敗の理由は読み直しの側で出る）
    reloadForBodyKit(partId, 'in-place-failed');
    return;
  } finally {
    if (timer) clearTimeout(timer);
    bodyKitSwitching = false;
    bodyKitSelect.disabled = false;
    partOptionControls?.querySelectorAll('select').forEach(item => { item.disabled = false; });
    if (statusShown && status.textContent === t('status.body_kit_preparing')) setStatus('');
    requestRender();
  }
}

// 部品の選択（URL の part-selection）を、GLB の部品の候補に合わせて決める。以前はここで旧い部品の欄（#parts）も
// 作っていたが、中身が空で隠れたままだったので欄は消した（2026-11-28）。部品の選択肢は part-option-controls。
function preparePartControls(options) {
  selectedPartOptions = new Map();
  selectablePartGroups = new Map();
  for (const option of Array.isArray(options) ? options : []) {
    const partType = String(option?.part_type || '');
    const id = Number(option?.id);
    if (!partType || !Number.isInteger(id)) continue;
    if (!selectablePartGroups.has(partType)) selectablePartGroups.set(partType, []);
    selectablePartGroups.get(partType).push({
      id,
      level: Number(option?.level) || 0,
      stock: option?.stock === true,
    });
  }
  for (const [partType, optionsForPart] of selectablePartGroups) {
    const requestedId = requestedPartSelection.get(partType);
    const requestedOption = Number.isInteger(requestedId)
      ? optionsForPart.find(option => option.id === requestedId) || null
      : null;
    // r207：BodyKitの明示的な研究指定でも、選択状態を初期化する（このMapがnullのままだとlo4_stock_part幾何に戻る）。
    selectedPartOptions.set(partType, requestedOption && !requestedOption.stock ? requestedOption.id : null);
  }
}

async function loadTexture(url, color = false) {
  const response = await fetch(url, {signal: loadAbort.signal});
  if (!response.ok) throw new Error(`Texture load failed (${response.status}).`);
  const bitmap = await createImageBitmap(await response.blob(), {
    premultiplyAlpha: 'none', colorSpaceConversion: 'none',
  });
  if (viewerDisposed) { bitmap.close(); throw new Error('Viewer closed.'); }
  if (Math.max(bitmap.width, bitmap.height) > renderer.capabilities.maxTextureSize) {
    const dimensions = `${bitmap.width}x${bitmap.height}`;
    const maximum = renderer.capabilities.maxTextureSize;
    bitmap.close();
    throw new Error(
      `The prepared livery texture is ${dimensions}, but this graphics device supports up to ${maximum}px. `
      + 'Rebuild the preview with --quality 2.'
    );
  }
  const texture = trackTexture(new THREE.Texture(bitmap));
  texture.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  texture.flipY = false;
  texture.wrapS = THREE.ClampToEdgeWrapping;
  texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.anisotropy = color ? qualityProfile().anisotropy : 1;
  texture.needsUpdate = true;
  return texture;
}

function sectionArrays(contract, kind, projectionBounds) {
  const sourceRegions = Array.from({ length: SECTION_COUNT }, () => new THREE.Vector4());
  const paintRegions = Array.from({ length: SECTION_COUNT }, () => new THREE.Vector4());
  const facings = Array.from({ length: SECTION_COUNT }, () => new THREE.Vector3());
  const present = new Float32Array(SECTION_COUNT);
  const projectionAxes = Array.from({ length: SECTION_COUNT }, () => new THREE.Vector4());
  const projectionMinimum = Array.from({ length: SECTION_COUNT }, () => new THREE.Vector2(-1, -1));
  const projectionMaximum = Array.from({ length: SECTION_COUNT }, () => new THREE.Vector2(1, 1));
  const projectionMaskRegions = Array.from({ length: SECTION_COUNT }, () => new THREE.Vector4());
  for (const section of contract.sections || []) {
    const slot = Number(section.slot_index);
    if (!Number.isInteger(slot) || slot < 0 || slot >= SECTION_COUNT) continue;
    const source = section.source_region || [];
    const paint = section.paint_region || [];
    const facing = section.facing || [];
    const projectionAxis = section.projection_axis || [];
    const projectionMask = section.projection_mask_region || [];
    sourceRegions[slot].set(...source.map(Number));
    paintRegions[slot].set(...paint.map(Number));
    facings[slot].set(...facing.map(Number));
    projectionAxes[slot].set(...projectionAxis.map(Number));
    projectionMaskRegions[slot].set(...projectionMask.map(Number));
    const bounds = projectionBounds?.[slot];
    if (bounds?.valid) {
      projectionMinimum[slot].copy(bounds.minimum);
      projectionMaximum[slot].copy(bounds.maximum);
    }
    if (section.kind === kind) present[slot] = 1;
  }
  return {
    sourceRegions,
    paintRegions,
    facings,
    present,
    projectionAxes,
    projectionMinimum,
    projectionMaximum,
    projectionMaskRegions,
  };
}

function wheelArchSuppressionProfileForMesh(mesh) {
  const source = normalizedSourceEntry(mesh?.userData?.lo4_source_entry);
  const base = source.split('/').pop() || '';
  // r276：保全済みVivio GLBのピンクのWheel Arch面は従来のPaint領域だけでは説明できない。
  // フロントフェンダーと後部床にはUV3付きTrim Primitiveがあり、
  // meshCategory()がPaintへ補完している。
  // その内面はX方向で車輪中心より奥にあるため、タイヤ半径方向の切抜きは狭く保ち、
  // 対象面を実際に持つ原本Meshに対してだけ奥行きを広げる。
  if (base === 'fenders_a.modelbin') {
    return { key: 'deep-front-fenders', radiusScale: 1.015, halfWidthScale: 2.0, wheelMask: [true, true, false, false] };
  }
  if (base === 'body_a.modelbin') {
    return { key: 'deep-rear-body', radiusScale: 1.015, halfWidthScale: 2.0, wheelMask: [false, false, true, true] };
  }
  return { key: 'default', radiusScale: 1.015, halfWidthScale: 0.62, wheelMask: [true, true, true, true] };
}

function wheelArchCutoutUniformData(profile = null) {
  const assembly = activeVehicleAssembly();
  const order = ['front_left', 'front_right', 'rear_left', 'rear_right'];
  const centers = [];
  const halfWidths = [];
  let enabled = 0;
  const radiusScale = Number.isFinite(Number(profile?.radiusScale)) ? Number(profile.radiusScale) : 1.015;
  const halfWidthScale = Number.isFinite(Number(profile?.halfWidthScale)) ? Number(profile.halfWidthScale) : 0.62;
  const wheelMask = Array.isArray(profile?.wheelMask) && profile.wheelMask.length === 4
    ? profile.wheelMask.map(Boolean)
    : [true, true, true, true];
  for (let index = 0; index < order.length; index += 1) {
    const name = order[index];
    const center = assembly?.wheel_centers?.[name];
    const dims = wheelAssemblyDimensions(assembly, name);
    const radius = Number(dims?.tireRadius);
    const width = Number(dims?.tireWidth);
    if (Array.isArray(center) && center.length === 3 && center.every(v => Number.isFinite(Number(v))) && Number.isFinite(radius) && radius > 0) {
      const active = wheelMask[index] === true;
      centers.push(new THREE.Vector4(Number(center[0]), Number(center[1]), Number(center[2]), active ? radius * radiusScale : 0.0));
      halfWidths.push(active ? (Number.isFinite(width) && width > 0 ? width * halfWidthScale : radius * 0.42) : 0.0);
      enabled += 1;
    } else {
      centers.push(new THREE.Vector4(0, 0, 0, 0));
      halfWidths.push(0);
    }
  }
  return { centers, halfWidths, enabled };
}

function applyWheelArchSuppressionProfileToMaterial(material, profile) {
  if (!material) return;
  const data = wheelArchCutoutUniformData(profile);
  const uniforms = material.uniforms || material.userData?.lo4Uniforms;
  if (!uniforms) return;
  if (uniforms.lo4WheelArchCenters) uniforms.lo4WheelArchCenters.value = data.centers;
  if (uniforms.lo4WheelArchHalfWidths) uniforms.lo4WheelArchHalfWidths.value = data.halfWidths;
  if (uniforms.lo4WheelArchEnabled) uniforms.lo4WheelArchEnabled.value = data.enabled;
  material.userData.lo4WheelArchSuppressionProfile = profile?.key || 'default';
}

function sectionAwareMaterial(
  paintTexture,
  maskTextures,
  baseColor,
  kind,
  allowedSides,
  projectionSides,
  projectionBounds,
  directUv,
  transparent = false,
  displayMode = 'lit'
) {
  const arrays = sectionArrays(renderContract, kind, projectionBounds);
  const isGlass = kind === 'glass';
  const flatGlass = isGlass && glassMode === 'flat';
  const disableGlassLivery = isGlass && glassMode === 'off';
  const analysisOutput = displayMode === 'decal_alpha'
    ? `float value = decal.a;
        gl_FragColor = vec4(vec3(value), 1.0);`
    : displayMode === 'decal_luma'
      ? `float value = dot(decal.rgb, vec3(0.2126, 0.7152, 0.0722)) * decal.a;
        gl_FragColor = vec4(vec3(value), 1.0);`
      : displayMode === 'base_paint_mask'
        ? `float sectionMask = bestSlot >= 0 ? 1.0 : 0.0;
        float baseExposure = sectionMask * (1.0 - clamp(decal.a, 0.0, 1.0));
        gl_FragColor = vec4(baseColor * baseExposure, 1.0);`
      : '';
  const material = trackMaterial(new THREE.ShaderMaterial({
    uniforms: {
      paintMap: { value: paintTexture },
      maskMap0: { value: maskTextures[0] },
      maskMap1: { value: maskTextures[1] },
      maskMap2: { value: maskTextures[2] },
      sourceRegions: { value: arrays.sourceRegions },
      paintRegions: { value: arrays.paintRegions },
      sideFacing: { value: arrays.facings },
      enabledSlots: { value: arrays.present },
      meshAllowedSlots: { value: allowedSlotArray(allowedSides) },
      meshProjectionSlots: { value: allowedSlotArray(projectionSides) },
      projectionAxis: { value: arrays.projectionAxes },
      projectionMinimum: { value: arrays.projectionMinimum },
      projectionMaximum: { value: arrays.projectionMaximum },
      projectionMaskRegion: { value: arrays.projectionMaskRegions },
      useDirectUv: { value: directUv ? 1.0 : 0.0 },
      baseColor: { value: new THREE.Color(baseColor) },
      keyDirection: { value: new THREE.Vector3(0.45, 0.9, 0.55).normalize() },
      lo4GlassAlphaProfile: { value: (() => {
        const profile = glassOpacityProfileForEnvironment(environmentMode);
        return new THREE.Vector4(profile.front, profile.rear, profile.top, profile.side);
      })() },
      lo4GlassDefaultAlpha: { value: glassOpacityProfileForEnvironment(environmentMode).fallback },
      lo4WheelArchCenters: { value: wheelArchCutoutUniformData().centers },
      lo4WheelArchHalfWidths: { value: wheelArchCutoutUniformData().halfWidths },
      lo4WheelArchEnabled: { value: wheelArchCutoutUniformData().enabled },
      lo4OpenPartClosed: OPEN_PART_CLOSED_UNIFORM,
    },
    vertexShader: `
      ${directUv ? 'attribute vec2 uv3;' : ''}
      ${OPEN_PART_VERTEX_DECLARATIONS}
      varying vec2 atlasUv;
      varying vec3 worldNormalValue;
      varying vec3 worldPositionValue;
      void main() {
        atlasUv = ${directUv ? 'vec2(uv3.x * 0.5, uv3.y)' : 'vec2(0.0)'};
        vec4 worldPosition = modelMatrix * vec4(position, 1.0);
        // 開く部品：模様と光の計算は閉じた姿勢の座標で行う（2026-12-07。動かない部品は単位の行列）
        mat4 lo4Closed = lo4OpenPartClosedMatrix();
        worldPositionValue = (lo4Closed * worldPosition).xyz;
        worldNormalValue = normalize(mat3(lo4Closed) * mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * worldPosition;
      }
    `,
    fragmentShader: `
      uniform sampler2D paintMap;
      uniform sampler2D maskMap0;
      uniform sampler2D maskMap1;
      uniform sampler2D maskMap2;
      uniform vec4 sourceRegions[${SECTION_COUNT}];
      uniform vec4 paintRegions[${SECTION_COUNT}];
      uniform vec3 sideFacing[${SECTION_COUNT}];
      uniform float enabledSlots[${SECTION_COUNT}];
      uniform float meshAllowedSlots[${SECTION_COUNT}];
      uniform float meshProjectionSlots[${SECTION_COUNT}];
      uniform vec4 projectionAxis[${SECTION_COUNT}];
      uniform vec2 projectionMinimum[${SECTION_COUNT}];
      uniform vec2 projectionMaximum[${SECTION_COUNT}];
      uniform vec4 projectionMaskRegion[${SECTION_COUNT}];
      uniform float useDirectUv;
      uniform vec3 baseColor;
      uniform vec3 keyDirection;
      uniform vec4 lo4GlassAlphaProfile;
      uniform float lo4GlassDefaultAlpha;
      uniform vec4 lo4WheelArchCenters[4];
      uniform float lo4WheelArchHalfWidths[4];
      uniform int lo4WheelArchEnabled;
      varying vec2 atlasUv;
      varying vec3 worldNormalValue;
      varying vec3 worldPositionValue;

      float slotCoverage(int slot, vec4 page0, vec4 page1, vec4 page2) {
        if (slot == 0) return page0.r;
        if (slot == 1) return page0.g;
        if (slot == 2) return page0.b;
        if (slot == 3) return page0.a;
        if (slot == 4) return page1.r;
        if (slot == 5) return page1.g;
        if (slot == 6) return page1.b;
        if (slot == 7) return page1.a;
        if (slot == 8) return page2.r;
        if (slot == 9) return page2.g;
        return page2.b;
      }

      float axisComponent(vec3 value, float axis) {
        if (axis < 0.5) return value.x;
        if (axis < 1.5) return value.y;
        return value.z;
      }

      ${isGlass ? `float glassBaseAlpha(int slot) {
        ${flatGlass ? 'return 0.55;' : `
        if (slot == 6) return lo4GlassAlphaProfile.x;
        if (slot == 7) return lo4GlassAlphaProfile.y;
        if (slot == 8) return lo4GlassAlphaProfile.z;
        if (slot == 9 || slot == 10) return lo4GlassAlphaProfile.w;
        return lo4GlassDefaultAlpha;`}
      }` : ''}

      void main() {
        vec3 normalValue = normalize(worldNormalValue);
        float bestCoverage = 0.0;
        float bestFacing = -1.0;
        int bestSlot = -1;
        vec2 bestAtlasUv = atlasUv;
        ${directUv ? `vec4 directPage0 = texture2D(maskMap0, atlasUv);
        vec4 directPage1 = texture2D(maskMap1, atlasUv);
        vec4 directPage2 = texture2D(maskMap2, atlasUv);` : ''}
        for (int slot = 0; slot < ${SECTION_COUNT}; ++slot) {
          if (
            enabledSlots[slot] < 0.5
            || meshAllowedSlots[slot] < 0.5
            || dot(sideFacing[slot], normalValue) <= 0.0
          ) continue;
          vec2 candidateUv = atlasUv;
          if (useDirectUv < 0.5) {
            if (meshProjectionSlots[slot] < 0.5) continue;
            vec4 axis = projectionAxis[slot];
            vec2 minimum = projectionMinimum[slot];
            vec2 range = projectionMaximum[slot] - minimum;
            if (range.x <= 0.000001 || range.y <= 0.000001) continue;
            vec2 axisValue = vec2(
              axisComponent(worldPositionValue, axis.x) * axis.z,
              axisComponent(worldPositionValue, axis.y) * axis.w
            );
            vec2 normalized = (axisValue - minimum) / range;
            vec4 maskRegion = projectionMaskRegion[slot];
            candidateUv = vec2(
              mix(maskRegion.x, maskRegion.y, normalized.x),
              mix(maskRegion.z, maskRegion.w, normalized.y)
            );
          }
          if (
            candidateUv.x < 0.0 || candidateUv.x > 1.0
            || candidateUv.y < 0.0 || candidateUv.y > 1.0
          ) continue;
          vec4 page0 = ${directUv ? 'directPage0' : 'texture2D(maskMap0, candidateUv)'};
          vec4 page1 = ${directUv ? 'directPage1' : 'texture2D(maskMap1, candidateUv)'};
          vec4 page2 = ${directUv ? 'directPage2' : 'texture2D(maskMap2, candidateUv)'};
          float candidate = slotCoverage(slot, page0, page1, page2);
          if (candidate <= 0.5) continue;
          float facing = dot(sideFacing[slot], normalValue);
          bool better = useDirectUv >= 0.5
            ? candidate > bestCoverage
            : facing >= bestFacing;
          if (better) {
            bestCoverage = candidate;
            bestFacing = facing;
            bestSlot = slot;
            bestAtlasUv = candidateUv;
          }
        }

        vec4 decal = vec4(0.0);
        if (bestSlot >= 0 && bestCoverage > 0.5) {
          vec4 source = sourceRegions[bestSlot];
          vec2 sourceSize = source.zw - source.xy;
          if (sourceSize.x > 0.000001 && sourceSize.y > 0.000001) {
            vec2 sectionUv = clamp((bestAtlasUv - source.xy) / sourceSize, 0.0, 1.0);
            vec4 paint = paintRegions[bestSlot];
            vec2 paintUv = mix(paint.xy, paint.zw, sectionUv);
            decal = texture2D(paintMap, paintUv);
            decal.a *= bestCoverage;
          }
        }
        ${kind === 'body' ? `
        // r271：車体外板の裏面とGameDBで境界を定めたWheel開口内面は、
        // Paint／Liveryの受け面ではない。巻き方向の差に強いDoubleSideは維持しつつ、
        // 該当Fragmentを破棄してWheel Archから裏側の外板Paintが見えないようにする。
        if (!gl_FrontFacing) discard;
        for (int lo4Wheel = 0; lo4Wheel < 4; ++lo4Wheel) {
          if (lo4Wheel >= lo4WheelArchEnabled) break;
          vec4 arch = lo4WheelArchCenters[lo4Wheel];
          vec3 delta = worldPositionValue - arch.xyz;
          if (length(delta.yz) < arch.w && abs(delta.x) < lo4WheelArchHalfWidths[lo4Wheel]) discard;
        }` : ''}
        ${isGlass ? `
        if (!gl_FrontFacing || ${disableGlassLivery ? 'true' : 'false'}) {
          decal.a = 0.0;
        }` : ''}

        ${analysisOutput || `vec3 colorValue = mix(baseColor, decal.rgb, decal.a);
        float diffuse = 0.42 + 0.58 * max(dot(normalValue, keyDirection), 0.0);
        float edge = pow(
          1.0 - max(dot(normalValue, normalize(cameraPosition - worldPositionValue)), 0.0),
          3.0
        );
        vec3 lit = colorValue * diffuse + vec3(0.06, 0.11, 0.14) * edge;
        gl_FragColor = vec4(lit, ${isGlass ? 'mix(glassBaseAlpha(bestSlot), 1.0, decal.a)' : '1.0'});`}
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
    transparent,
    depthWrite: !transparent,
    side: THREE.DoubleSide,
  }));
  material.userData.lo4Uniforms = material.uniforms;
  return material;
}

function decalAlphaSectionAwareMaterial(
  paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides, projectionBounds, directUv, transparent = false
) {
  return sectionAwareMaterial(
    paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides,
    projectionBounds, directUv, transparent, 'decal_alpha'
  );
}

function decalLumaSectionAwareMaterial(
  paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides, projectionBounds, directUv, transparent = false
) {
  return sectionAwareMaterial(
    paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides,
    projectionBounds, directUv, transparent, 'decal_luma'
  );
}


function basePaintDirectSectionAwareMaterial(
  paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides, projectionBounds, directUv, transparent = false
) {
  const isGlass = kind === 'glass';
  const material = trackMaterial(new THREE.MeshBasicMaterial({
    color: isGlass ? 0x202a31 : baseColor,
    transparent: isGlass,
    opacity: isGlass ? 0.48 : 1.0,
    depthWrite: !isGlass,
    side: isGlass ? THREE.DoubleSide : THREE.FrontSide,
  }));
  material.userData.lo4MaterialMode = 'base-paint-direct-v2-body-frontside';
  return material;
}


function basePaintMaskSectionAwareMaterial(
  paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides, projectionBounds, directUv, transparent = false
) {
  return sectionAwareMaterial(
    paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides,
    projectionBounds, directUv, transparent, 'base_paint_mask'
  );
}

function liveryColorGradeForEnvironment(mode = environmentMode) {
  // 未承認の色味補正を既定で変えず、研究URLでは入力色補正の寄与のみ切り分ける。
  if (sourceLiveryNeutralResearch) return { saturation:1.0, brightness:1.0, contrast:1.0, warmChroma:1.0, warmDensity:1.0, pinkRedGain:1.0, pinkBlueGain:1.0 };
  return mode === 'home_soft'
    ? { saturation: 1.36, brightness: 1.00, contrast: 1.14, warmChroma: 1.22, warmDensity: 0.94, pinkRedGain: 0.96, pinkBlueGain: 1.08 }
    : { saturation: 1.0, brightness: 1.0, contrast: 1.0, warmChroma: 1.0, warmDensity: 1.0, pinkRedGain: 1.0, pinkBlueGain: 1.0 };
}

function glassOpacityProfileForEnvironment(mode = environmentMode) {
  return mode === 'home_soft'
    ? { front: 0.50, rear: 0.96, top: 0.96, side: 0.98, fallback: 0.96, baseColor: 0x0b1117 }
    : { front: 0.20, rear: 0.62, top: 0.70, side: 0.74, fallback: 0.68, baseColor: 0x202a31 };
}

// ペイントの記録のうち、仕上げ 0 で色だけを持つ塗る場所（窓ガラス・トウフック）。値は塗る場所の名前の FNV-1a 64
// （GLB の lo4fh6_material_binding_hash と同じ表記）。2026-11-29
const WINDOW_GLASS_PAINT_BINDING = '9582FD1BA2FFF9A4';
const TOW_HOOK_PAINT_BINDING = '471A5FA481625396';
const WINDSHIELD_GLASS_SIDES = 64;
// 窓の色を足す強さ（線形の色に掛ける）。黒の記録は足す色が 0 なので、今までの見た目のまま。
const WINDOW_TINT_COLOR_GAIN = 0.30;
// 窓のガラスの上塗りの強さ（2026-12-23）。原本の窓のシェーダー（car_window の CarLightScenario の PSO を dxc で読んだ）は、
// 映り込みを F0＝0.04 の 1 層（環境の重み F0×A＋B、解析の DFG）で足すだけで、上塗りの引数も 2 つ目の層も無い
// （引数は GlassColor・PlayerColorSwitch・雨の筋などだけ）。今までは地の層（F0 0.04）に上塗り 0.72 を重ねて映り込みが
// 約 1.7 倍あり、明るい部屋を映す照明（Xbox風）で横の窓が灰色に見えていた（見本はどの照明でもほぼ黒）。
const WINDOW_GLASS_CLEARCOAT = 0.0;

// 結び付けの値の塗る場所の、ペイントの記録の色（'#rrggbb'）。記録が無い・既定・メーカー指定色なら null。
function paintRecordColorForBinding(binding) {
  const proof = renderContract?.named_paint_groups;
  if (proof?.schema !== 'lo4fh6.named-paint-groups.v1' || !proof.records_by_binding) return null;
  const row = proof.records_by_binding[binding];
  const hex = String(row?.record_rgba_hex || '');
  if (row?.state !== 'custom' || !/^#[0-9a-f]{8}$/i.test(hex)) return null;
  return hex.slice(0, 7).toLowerCase();
}

// ペイントで選んだ窓ガラスの色（WindowGlass の記録）を、窓の不透明度と色の表に入れる。
// 原本の窓の材質（car_window。全件の撮影の 65 車種の窓の材質 171 個のうち窓はすべてこの族）は、利用者の色
// （g_CarUserColor0）を PlayerColorSwitchBool が真の窓だけに使う。横・後ろの窓は真、前の窓（glass_windshield）は偽
// なので、前の窓には当てない。色は通る光の色（黒＝いちばん濃い、明るい色ほど透ける）として、
// 不透明度を、黒（今の見た目）から前の窓（透ける窓）の値へ、色の明るさに応じて寄せ、色を足す。
// 記録の無いペイントは今までどおり（記録が無いときのゲームの窓の濃さは未確認）。
// 窓の原本の色（2026-12-06）：窓の材質の PlayerColorSwitchBool（body_trim_colors.window_glass）が分かれば、それで
// ペイントの記録を使う窓か決める（分からない窓は今までどおり、前の窓＝投影の面が前だけの材質を除く）。記録を使わない窓・
// 記録の無いペイントの窓は、原本の GlassColorColorParam（windowOriginalGlassProfile）で描く。
function windowTintedGlassProfile(profile, projectionSides, original = null) {
  const tint = paintRecordColorForBinding(WINDOW_GLASS_PAINT_BINDING);
  const usesPlayerColor = typeof original?.player_color_switch === 'boolean'
    ? original.player_color_switch : Number(projectionSides) !== WINDSHIELD_GLASS_SIDES;
  if (!tint || !usesPlayerColor) return windowOriginalGlassProfile(profile, original);
  const color = new THREE.Color(tint);
  const luminance = Math.max(0, Math.min(1, 0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b));
  const clear = Math.sqrt(luminance);
  const toward = value => value + (profile.front - value) * clear;
  const base = new THREE.Color(profile.baseColor);
  base.r += color.r * WINDOW_TINT_COLOR_GAIN;
  base.g += color.g * WINDOW_TINT_COLOR_GAIN;
  base.b += color.b * WINDOW_TINT_COLOR_GAIN;
  return {...profile, rear: toward(profile.rear), top: toward(profile.top), side: toward(profile.side),
    fallback: toward(profile.fallback), baseColor: base.getHex(), windowTint: tint};
}

// 原本の窓の色（通る光の色、GlassColorColorParam）を、窓の不透明度と色の表に入れる（2026-12-06）。
// 原本の窓の材質の色は、横 glass_window_side #a5b9b9（線形の明るさ 0.46）・後ろ glass_window_rear #a0a0a0（0.35）・
// 前 glass_windshield #d0e8e7（0.76）。光を通す割合（明るさ）は、今の表の値と合う：後ろ 1−0.35＝0.65（表の後ろ 0.62）、
// 前 1−0.76＝0.24（表の前 0.20）。そこで、表の値（場面ごとに決めた値）を、いちばん濃い純正の窓（後ろ、0.35）を
// 基準に、吸う割合（1−明るさ）の比だけ前の窓の値へ寄せる（後ろの色は今のまま、横は比 0.83 で少し透ける）。
// 色合いは、窓の地の色に「原本の色÷明るさ」を掛ける（明るさは変えず、横・前の窓は少し青緑になる）。
// 原本の色が無い窓は今までどおり。
const WINDOW_DARKEST_STOCK_GLASS_LUMINANCE = 0.3515;
function windowOriginalGlassProfile(profile, original) {
  const hex = String(original?.glass_rgba_hex || '');
  if (!/^#[0-9a-f]{8}$/i.test(hex)) return profile;
  const color = new THREE.Color(hex.slice(0, 7));
  const luminance = Math.max(0, Math.min(1, 0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b));
  if (luminance <= 0.001) return profile;
  const absorb = Math.max(0, Math.min(1, (1 - luminance) / (1 - WINDOW_DARKEST_STOCK_GLASS_LUMINANCE)));
  const toward = value => profile.front + (value - profile.front) * absorb;
  const base = new THREE.Color(profile.baseColor);
  base.r = Math.min(1, base.r * color.r / luminance);
  base.g = Math.min(1, base.g * color.g / luminance);
  base.b = Math.min(1, base.b * color.b / luminance);
  return {...profile, rear: toward(profile.rear), top: toward(profile.top), side: toward(profile.side),
    fallback: toward(profile.fallback), baseColor: base.getHex(), windowOriginalTint: hex.slice(0, 7).toLowerCase()};
}

// 部品（窓）の原本の窓の色の記録（body_trim_colors.window_glass）。無ければ null。
function windowGlassOriginalForMesh(mesh) {
  const records = renderContract?.body_trim_colors?.window_glass;
  if (!records || typeof records !== 'object') return null;
  const sha = String(mesh?.userData?.lo4fh6_original_material_sha256
    || mesh?.geometry?.userData?.lo4fh6_original_material_sha256 || '').toLowerCase();
  const record = /^[0-9a-f]{64}$/.test(sha) ? records[sha] : null;
  if (record && /^#[0-9a-f]{8}$/i.test(String(record.glass_rgba_hex || ''))) return record;
  return windowGlassOriginalFromTrimRecord(mesh);
}

// 窓の表（window_glass）に無い窓の、部品の色の記録（body_trim_colors.groups）にある原本の窓の色（2026-12-09）。
// 窓の表は GLB の役割が glass の部品だけから作るので、原本が窓のシェーダーでも役割が trim の部品（#235 で窓として
// 描く 1397 の屋根の窓 glassT_a 等）や、表の名前の条件に当たらない窓（同じ車の glassR_a の 2 つ目の置き場所）は、
// 窓の色の記録を持たず、いちばん濃い既定の窓（不透明度 0.96）で描いていた。部品の色の記録は同じ原本（MatI →
// MaterialBin → ShaderBin の GlassColorColorParam）から読んだ色を持つ。使う人の色の切り替え（PlayerColorSwitchBool）は
// この記録に無いので null（今までどおり、投影の面が前だけの窓を除いて記録を使う）。
function windowGlassOriginalFromTrimRecord(mesh) {
  const record = sourceTrimRecordForMesh(mesh);
  const hex = String(record?.glass_rgba_hex || '');
  if (record?.surface !== 'glass' || !WINDOW_SHADER_FAMILY.test(String(record.shader_family || ''))
      || !/^#[0-9a-f]{8}$/i.test(hex)) return null;
  return {shader_family: record.shader_family, material_path: record.material_path || null,
    glass_rgba_hex: hex, glass_color_linear: record.glass_color_linear || null, player_color_switch: null,
    source: 'body_trim_groups'};
}

// 窓の材質 1 つに、窓の色を入れた表の値を入れる（作った直後と、場面の切り替えのとき）。
function applyWindowTintToGlassMaterial(material, baseProfile = glassOpacityProfileForEnvironment(environmentMode)) {
  const profile = windowTintedGlassProfile(baseProfile, material?.userData?.lo4GlassProjectionSides,
    material?.userData?.lo4WindowGlassOriginal || null);
  const uniforms = material?.userData?.lo4Uniforms;
  if (uniforms?.lo4GlassAlphaProfile) {
    uniforms.lo4GlassAlphaProfile.value.set(profile.front, profile.rear, profile.top, profile.side);
  }
  if (uniforms?.lo4GlassDefaultAlpha) uniforms.lo4GlassDefaultAlpha.value = profile.fallback;
  if (material?.color) material.color.setHex(profile.baseColor);
  if (material?.userData) {
    material.userData.lo4WindowTint = profile.windowTint || null;
    material.userData.lo4WindowOriginalTint = profile.windowTint ? null : (profile.windowOriginalTint || null);
  }
}

// 窓の材質の調べの口（2026-12-09。撮影の道具が窓ごとの色・不透明度・原本の窓の記録・模様の層を読む）
function windowGlassProbe(root) {
  const rows = [];
  root?.traverse?.(mesh => {
    if (!mesh?.isMesh || !glassMaterials.includes(mesh.material)) return;
    const uniforms = mesh.material.userData?.lo4Uniforms;
    rows.push({
      name: mesh.name,
      source: String(mesh.userData?.lo4fh6_source_mesh_name || mesh.userData?.lo4_source_mesh_name || ''),
      trim: mesh.userData?.lo4WindowGlassTrim || null,
      original: mesh.material.userData?.lo4WindowGlassOriginal || null,
      tint: mesh.material.userData?.lo4WindowTint || null,
      originalTint: mesh.material.userData?.lo4WindowOriginalTint || null,
      color: mesh.material.color ? `#${mesh.material.color.getHexString()}` : null,
      alpha: uniforms?.lo4GlassAlphaProfile?.value?.toArray?.() || null,
      fallback: uniforms?.lo4GlassDefaultAlpha?.value ?? null,
      overlay: mesh.userData?.lo4fh6_livery_overlay_added === true,
      visible: mesh.visible,
    });
  });
  return rows;
}

// トウフック（TowHook の記録）の色で描く部品か。結び付けの値が TowHook の部品だけ。色が無ければ null。
function towHookRecordTrimColor(mesh) {
  const binding = String(mesh?.userData?.lo4_material_binding_hash || mesh?.userData?.lo4fh6_material_binding_hash
    || mesh?.geometry?.userData?.lo4fh6_material_binding_hash || '').toUpperCase();
  if (binding !== TOW_HOOK_PAINT_BINDING) return null;
  const hex = paintRecordColorForBinding(TOW_HOOK_PAINT_BINDING);
  return hex ? {hex: 'towhook:' + hex, color: Number.parseInt(hex.slice(1), 16)} : null;
}

function applyLiveryColorGrade() {
  const grade = liveryColorGradeForEnvironment(environmentMode);
  for (const material of [...paintMaterials, ...glassMaterials]) {
    const uniforms = material?.userData?.lo4Uniforms;
    if (!uniforms) continue;
    if (uniforms.lo4LiverySaturation) uniforms.lo4LiverySaturation.value = grade.saturation;
    if (uniforms.lo4LiveryBrightness) uniforms.lo4LiveryBrightness.value = grade.brightness;
    if (uniforms.lo4LiveryContrast) uniforms.lo4LiveryContrast.value = grade.contrast;
    if (uniforms.lo4LiveryWarmChroma) uniforms.lo4LiveryWarmChroma.value = grade.warmChroma;
    if (uniforms.lo4LiveryWarmDensity) uniforms.lo4LiveryWarmDensity.value = grade.warmDensity;
    if (uniforms.lo4LiveryPinkRedGain) uniforms.lo4LiveryPinkRedGain.value = grade.pinkRedGain;
    if (uniforms.lo4LiveryPinkBlueGain) uniforms.lo4LiveryPinkBlueGain.value = grade.pinkBlueGain;
    if (uniforms.lo4BaseClearcoatScale) {
      const materialScale = Number(material?.userData?.lo4BaseClearcoatScaleHomeSoft);
      const candidateScale = Number(basePaintViewerCandidate().base_clearcoat_scale_home_soft);
      uniforms.lo4BaseClearcoatScale.value = environmentMode === 'home_soft'
        ? (Number.isFinite(materialScale) ? materialScale : (Number.isFinite(candidateScale) ? candidateScale : 0.22))
        : 1.0;
    }
  }
}

function applyGlassOpacityProfile() {
  const profile = glassOpacityProfileForEnvironment(environmentMode);
  for (const material of glassMaterials) {
    if (!material?.userData?.lo4Uniforms) continue;
    // 窓の色（ペイントの WindowGlass の記録）は材質ごと（前の窓には当てない）
    applyWindowTintToGlassMaterial(material, profile);
  }
}

function sectionAwarePbrMaterial(
  paintTexture,
  maskTextures,
  baseColor,
  kind,
  allowedSides,
  projectionSides,
  projectionBounds,
  directUv,
  transparent = false,
  profile = 'physical',
  sourceFinish = null
) {
  const arrays = sectionArrays(renderContract, kind, projectionBounds);
  const responseProbe = materialResponseProbe(profile);
  const sourceBoundPaint = profile === 'asset_routing' && kind === 'body' && sourceFinish
    ? researchSourceFinishCandidate(sourceFinish) : null;
  // 部品ごとの仕上げ（2026-11-29）：記録の仕上げが車体と違う部品は、その仕上げの光り方で描く。
  const partPaint = profile === 'asset_routing' && kind === 'body' && sourceFinish && !sourceBoundPaint
    && sourceFinishDiffersFromBasePaint(sourceFinish) ? sourceFinishPartPaint(sourceFinish) : null;
  const finishLook = finishLookForMaterial(profile, kind, sourceFinish, sourceBoundPaint, partPaint);
  const orangePeel = orangePeelLookForMaterial(profile, kind, sourceFinish, sourceBoundPaint, partPaint);
  const baseCandidate = basePaintViewerCandidate(sourceBoundPaint || partPaint || assetRoutingBasePaint());
  const candidateClearcoatScaleHomeSoft = Number(baseCandidate.base_clearcoat_scale_home_soft);
  const baseClearcoatScaleHomeSoft = Number.isFinite(Number(responseProbe.clearcoatScaleHomeSoft))
    ? Number(responseProbe.clearcoatScaleHomeSoft)
    : (Number.isFinite(candidateClearcoatScaleHomeSoft) ? candidateClearcoatScaleHomeSoft : 0.22);
  const uniforms = {
    paintMap: { value: paintTexture },
    maskMap0: { value: maskTextures[0] },
    maskMap1: { value: maskTextures[1] },
    maskMap2: { value: maskTextures[2] },
    sourceRegions: { value: arrays.sourceRegions },
    paintRegions: { value: arrays.paintRegions },
    sideFacing: { value: arrays.facings },
    enabledSlots: { value: arrays.present },
    meshAllowedSlots: { value: allowedSlotArray(allowedSides) },
    meshProjectionSlots: { value: allowedSlotArray(projectionSides) },
    projectionAxis: { value: arrays.projectionAxes },
    projectionMinimum: { value: arrays.projectionMinimum },
    projectionMaximum: { value: arrays.projectionMaximum },
    projectionMaskRegion: { value: arrays.projectionMaskRegions },
    useDirectUv: { value: directUv ? 1.0 : 0.0 },
    lo4LiverySaturation: { value: liveryColorGradeForEnvironment(environmentMode).saturation },
    lo4LiveryBrightness: { value: liveryColorGradeForEnvironment(environmentMode).brightness },
    lo4LiveryContrast: { value: liveryColorGradeForEnvironment(environmentMode).contrast },
    lo4LiveryWarmChroma: { value: liveryColorGradeForEnvironment(environmentMode).warmChroma },
    lo4LiveryWarmDensity: { value: liveryColorGradeForEnvironment(environmentMode).warmDensity },
    lo4LiveryPinkRedGain: { value: liveryColorGradeForEnvironment(environmentMode).pinkRedGain },
    lo4LiveryPinkBlueGain: { value: liveryColorGradeForEnvironment(environmentMode).pinkBlueGain },
    lo4BaseClearcoatScale: { value: environmentMode === 'home_soft' ? baseClearcoatScaleHomeSoft : 1.0 },
    lo4GlassAlphaProfile: { value: (() => {
      const profile = glassOpacityProfileForEnvironment(environmentMode);
      return new THREE.Vector4(profile.front, profile.rear, profile.top, profile.side);
    })() },
    lo4GlassDefaultAlpha: { value: glassOpacityProfileForEnvironment(environmentMode).fallback },
    lo4WheelArchCenters: { value: wheelArchCutoutUniformData().centers },
    lo4WheelArchHalfWidths: { value: wheelArchCutoutUniformData().halfWidths },
    lo4WheelArchEnabled: { value: wheelArchCutoutUniformData().enabled },
  };
  const isGlass = kind === 'glass';
  const assetRouting = isAssetRoutingMode(profile);
  const reflectionOnly = profile === 'reflection_only';
  const reflectionBoost = profile === 'reflection_boost';
  const physical = profile === 'physical' || assetRouting || reflectionOnly || reflectionBoost;
  const disableGlassLivery = isGlass && glassMode === 'off';
  const basePaint = (assetRouting || reflectionOnly || reflectionBoost)
    ? (sourceBoundPaint || partPaint || assetRoutingBasePaint()) : {};
  const viewerCandidate = profile === 'asset_routing_r175_baseline'
    ? r175AutomotiveBaselineCandidate(basePaint)
    : basePaintViewerCandidate(basePaint);
  // 車体の塗装のラメの粒。部品ごとの仕上げでは、その部品の記録の第 2 色で描く（Car 2467・3953 など）。
  // 部品の記録が車体全体の塗装と別の仕上げ・色で、その仕上げを描けないときは、全体のラメを持ち込まない
  // （Car 4212 の羽根は仕上げ 1 の濃い灰色。全体の黒＋金色のラメを混ぜると金色になっていた）。
  const flakeLayer = assetRouting && kind === 'body'
    ? (sourceBoundPaint ? basePaintFlakeLayer(researchSourceFinishFlakeInput(sourceFinish))
      : partPaint ? basePaintFlakeLayer(partPaint)
      : (sourceFinishDiffersFromBasePaint(sourceFinish, basePaint)
        && !sourceFinishIsManufacturerBasePaint(sourceFinish, basePaint) ? null : basePaintFlakeLayer(basePaint)))
    : null;
  const flopLayer = assetRouting && kind === 'body'
    ? (sourceBoundPaint ? basePaintFlopLayer(researchSourceFinishFlakeInput(sourceFinish))
      : partPaint ? basePaintFlopLayer(partPaint)
      : (sourceFinishDiffersFromBasePaint(sourceFinish, basePaint)
        && !sourceFinishIsManufacturerBasePaint(sourceFinish, basePaint) ? null : basePaintFlopLayer(basePaint)))
    : null;
  // 工場出荷色の 2 つの層（拡散と映り込み、basePaintFactoryMetalLayer）。車体の地の塗装だけ（部品ごとの仕上げには
  // 持ち込まない）。値が無い古い目録・使う人の色の系統は今までどおり（0）。
  // メーカー指定色の項目の材質の部品（partPaint.manufacturer_slot。2026-12-07）は、その工場出荷色の 2 つの層で描く。
  const factoryLayer = assetRouting && kind === 'body' && partPaint?.manufacturer_slot
    ? basePaintFactoryMetalLayer(partPaint)
    : assetRouting && kind === 'body' && !sourceBoundPaint && !partPaint
    && !(sourceFinishDiffersFromBasePaint(sourceFinish, basePaint) && !sourceFinishIsManufacturerBasePaint(sourceFinish, basePaint))
    ? basePaintFactoryMetalLayer(basePaint) : null;
  uniforms.lo4FactoryEnabled = { value: factoryLayer ? 1.0 : 0.0 };
  uniforms.lo4FactoryPaintColor = { value: factoryLayer ? factoryLayer.paintColor : new THREE.Color(0, 0, 0) };
  uniforms.lo4FactoryFlakeColor = { value: factoryLayer ? factoryLayer.flakeColor : new THREE.Color(0, 0, 0) };
  uniforms.lo4FactoryCoverage = { value: factoryLayer ? factoryLayer.coverage : 0.0 };
  uniforms.lo4FactoryFlakeRoughness = { value: factoryLayer ? factoryLayer.roughness : 0.4 };
  // 倍率の範囲。メーカー指定色の項目の材質の部品（Stripes・Body_SecondaryColor 等、partPaint.manufacturer_slot）は
  // 1 に固定し、材質の PaintColor・FlakeColor をそのまま使う（factoryMetalScaleRange の説明）。
  const factoryScaleRange = factoryMetalScaleRange(Boolean(partPaint?.manufacturer_slot));
  uniforms.lo4FactoryScaleRange = { value: new THREE.Vector2(factoryScaleRange[0], factoryScaleRange[1]) };
  uniforms.lo4FlopEnabled = { value: flopLayer ? 1.0 : 0.0 };
  uniforms.lo4MetalAmbientFloor = { value: METAL_AMBIENT_FLOOR };
  uniforms.lo4FlopColor = { value: flopLayer ? flopLayer.color : new THREE.Color(0, 0, 0) };
  uniforms.lo4FlopStrength = { value: flopLayer ? flopLayer.strength : 0.0 };
  uniforms.lo4FlopPower = { value: flopLayer ? flopLayer.power : 2.0 };
  uniforms.lo4FlakeColor = { value: flakeLayer ? flakeLayer.color : new THREE.Color(0, 0, 0) };
  uniforms.lo4FlakeFraction = { value: flakeLayer ? flakeLayer.fraction : 0.0 };
  uniforms.lo4FlakeStrength = { value: flakeLayer ? flakeLayer.strength : 0.0 };
  uniforms.lo4FlakeRoughness = { value: flakeLayer ? flakeLayer.roughness : 0.3 };
  uniforms.lo4FlakeDensity = { value: FLAKE_CELLS_PER_UNIT };
  uniforms.lo4FlakeTilt = { value: FLAKE_TILT };
  uniforms.lo4FlakeTint = { value: flakeLayer ? flakeLayer.tint : 0.0 };
  // ラメの色も見る角度で 2 色目へ移す（basePaintFlakeColors。移らない材質は 0）。
  uniforms.lo4FlakeFlopEnabled = { value: flakeLayer?.flopColor ? 1.0 : 0.0 };
  uniforms.lo4FlakeFlopColor = { value: flakeLayer?.flopColor ? flakeLayer.flopColor : new THREE.Color(0, 0, 0) };
  uniforms.lo4FlakeFlopPower = { value: flakeLayer?.flopColor ? flakeLayer.flopPower : 2.0 };
  // ラメの粒の向きで直接の光を映す量・係数・強さ（flakeAnisoGlitter。描かない材質は量 0）
  uniforms.lo4FlakeAnisoAmount = { value: flakeLayer ? flakeLayer.anisoAmount : 0.0 };
  uniforms.lo4FlakeAnisoGate = { value: flakeLayer ? flakeLayer.anisoGate : 0.0 };
  uniforms.lo4FlakeAnisoGain = { value: flakeLayer ? flakeLayer.anisoGain : 0.0 };
  const assetBaseRoughness = Number.isFinite(Number(responseProbe.roughness))
    ? Number(responseProbe.roughness)
    : (Number.isFinite(Number(viewerCandidate.roughness)) ? Number(viewerCandidate.roughness) : 0.23);
  const assetIndirectSpecularScale = Number.isFinite(Number(responseProbe.iblScale)) ? Number(responseProbe.iblScale) : 1.0;
  const assetBaseMetalness = Number.isFinite(Number(viewerCandidate.metalness)) ? Number(viewerCandidate.metalness) : 0.06;
  const assetEnvMapIntensity = Number.isFinite(Number(viewerCandidate.env_map_intensity)) ? Number(viewerCandidate.env_map_intensity) : 1.32;
  const assetShaderFamily = String(basePaint?.shader_family || '').toLowerCase();
  const assetAutomotivePaint = [
    'car_automotive_paint', 'car_automotive_paint_user',
    'car_candy_paint', 'car_candy_paint_user',
    'car_glitter_paint', 'car_glitter_paint_user',
  ].includes(assetShaderFamily);
  const assetAutomotiveBaselineCandidate = assetAutomotivePaint ? r175AutomotiveBaselineCandidate(basePaint) : viewerCandidate;
  const assetAutomotiveBaselineEnvMapIntensity = Number.isFinite(Number(assetAutomotiveBaselineCandidate.env_map_intensity))
    ? Number(assetAutomotiveBaselineCandidate.env_map_intensity) : assetEnvMapIntensity;
  // r180：MeshStandard／PhysicalMaterialのenvMapIntensityは材質全体に作用する。
  // r176でFlakeの確認用に上げた結果、Livery画素の反射まで明るくなった。
  // 材質全体の基準値は維持し、r176の増分だけを露出Baseの間接鏡面反射へ移す。
  const assetLocalizedAutomotiveResponse = assetRouting && assetAutomotivePaint && profile !== 'asset_routing_r175_baseline';
  const assetMaterialEnvMapIntensity = assetLocalizedAutomotiveResponse
    ? assetAutomotiveBaselineEnvMapIntensity : assetEnvMapIntensity;
  const assetBaseExposureEnvScale = assetLocalizedAutomotiveResponse && assetAutomotiveBaselineEnvMapIntensity > 0.000001
    ? Math.max(0.5, Math.min(1.5, assetEnvMapIntensity / assetAutomotiveBaselineEnvMapIntensity))
    : 1.0;
  const assetClearcoat = basePaintHasNoClearcoatLayer(basePaint, profile) ? 0.0
    : (Number.isFinite(Number(viewerCandidate.clearcoat)) ? Number(viewerCandidate.clearcoat) : 1.0);
  const assetClearcoatRoughness = Number.isFinite(Number(viewerCandidate.clearcoat_roughness)) ? Number(viewerCandidate.clearcoat_roughness) : 0.0;
  const assetFlakeResponseStrength = Number.isFinite(Number(viewerCandidate.flake_response_strength))
    ? Math.max(0.0, Math.min(1.0, Number(viewerCandidate.flake_response_strength))) : 0.0;
  const assetGlancingResponseStrength = Number.isFinite(Number(viewerCandidate.glancing_response_strength))
    ? Math.max(0.0, Math.min(0.35, Number(viewerCandidate.glancing_response_strength))) : 0.0;
  const assetGlancingFlopPower = Number.isFinite(Number(viewerCandidate.glancing_flop_power))
    ? Math.max(0.25, Math.min(8.0, Number(viewerCandidate.glancing_flop_power))) : 2.0;
  // Brushed法線をGlitterの元材質へ無断で流用しない。
  // 異なるShader familyに旧normalMapを流用しない。
  // 部品の仕上げが筋目・縞板の凹凸を持てば、その画像（2026-11-29）。部品の仕上げで凹凸が無ければ車体の凹凸を持ち込まない。
  const detailNormalTexture = finishLook.normal
    || ((sourceBoundPaint && sourceBoundPaint.shader_family !== 'car_standard_user') || partPaint
      ? null : detailNormalTextureForProfile(profile));
  const baseSettings = reflectionOnly
    ? {
        roughness: isGlass ? 0.06 : 0.015,
        metalness: isGlass ? 0.0 : Math.max(assetBaseMetalness, 0.72),
        envMapIntensity: isGlass ? 1.45 : 2.85,
      }
    : reflectionBoost
      ? {
          roughness: isGlass ? 0.07 : Math.min(assetBaseRoughness, 0.035),
          metalness: isGlass ? 0.0 : Math.max(assetBaseMetalness, 0.35),
          envMapIntensity: isGlass ? 1.28 : 2.1,
        }
      : physical
        ? {
            roughness: isGlass ? 0.16 : (assetRouting ? assetBaseRoughness : 0.23),
            metalness: isGlass ? 0.0 : (assetRouting ? assetBaseMetalness : 0.06),
            envMapIntensity: isGlass ? 1.05 : (assetRouting ? assetMaterialEnvMapIntensity : 1.32),
          }
        : {
            roughness: isGlass ? 0.22 : 0.38,
            metalness: isGlass ? 0.0 : 0.04,
            envMapIntensity: isGlass ? 0.38 : 0.48,
          };
  const constructor = physical ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial;
  // 上塗りの有無でシェーダーを分けない（2026-11-20）。three.js は clearcoat > 0 かどうかで別のシェーダーにするので、
  // 資源の割り当ての車体（ガラスでない）は、上塗りの無い仕上げでも three.js へは 0 より大きい値を渡し、シェーダーの中で
  // lo4ClearcoatEnabled（0 か 1）を掛けて強さを 0 にする。強さ 0 の上塗りの計算は「上塗り無し」と同じ値になる
  // （outgoingLight × (1 − 0 × Fcc) + 上塗りの映り込み × 0）。仕上げの違う新しいペイントのたびに作り直していた。
  // 窓のガラスは上塗りの層を持たない（2026-12-23。WINDOW_GLASS_CLEARCOAT の説明）。
  const intendedClearcoat = isGlass ? WINDOW_GLASS_CLEARCOAT : (assetRouting ? assetClearcoat : 1.0);
  const unifiedClearcoat = physical && assetRouting && !isGlass;
  uniforms.lo4ClearcoatEnabled = { value: unifiedClearcoat && !(intendedClearcoat > 0) ? 0.0 : 1.0 };
  // 細かい凹凸の有無でシェーダーを分けない（2026-11-20）。three.js は normalMap の有無で別のシェーダーにするので、
  // 資源の割り当ての材質（ガラスでない）には、凹凸の無いペイントでも平らなテクスチャを渡し、シェーダーの中で
  // lo4DetailNormalEnabled（0 か 1）で凹凸の塊を飛ばす（法線は凹凸の前のまま＝以前の「normalMap 無し」と同じ値）。
  // カーボンの地の塗装のペイントへ差し替えるたびに、シェーダーを作り直していた。凹凸の UV の番号が 1 のときは、
  // three.js の側で今までどおり別のシェーダーになる（平らなテクスチャは番号 0）。
  const detailNormalSlot = assetRouting && !isGlass;
  uniforms.lo4DetailNormalEnabled = { value: detailNormalSlot && detailNormalTexture ? 1.0 : 0.0 };
  const material = trackMaterial(new constructor({
    color: baseColor,
    roughness: baseSettings.roughness,
    metalness: baseSettings.metalness,
    envMapIntensity: baseSettings.envMapIntensity,
    ...(detailNormalSlot ? {
      normalMap: detailNormalTexture || flatDetailNormal(),
      normalScale: new THREE.Vector2(finishLook.normalScale, finishLook.normalScale),
    } : {}),
    // 仕上げの模様（迷彩・木目・プリズマカラー等）。光り方の画像だけの仕上げは白の画像で UV を渡す（2026-11-29）。
    ...(finishLook.map ? {map: finishLook.map} : {}),
    transparent,
    opacity: 1.0,
    depthWrite: !transparent,
    side: THREE.DoubleSide,
    // ゆず肌は上塗りの法線。資源の割り当ての車体は、ゆず肌の無い仕上げでも平らな画像を渡す（シェーダーを分けない）。
    ...(unifiedClearcoat ? {
      clearcoatNormalMap: orangePeel.map || flatDetailNormal(),
      clearcoatNormalScale: new THREE.Vector2(orangePeel.scale, orangePeel.scale),
    } : {}),
    ...(physical ? {
      clearcoat: unifiedClearcoat && !(intendedClearcoat > 0) ? 1.0 : intendedClearcoat,
      clearcoatRoughness: isGlass ? 0.08 : ((reflectionBoost || reflectionOnly) ? 0.0 : (assetRouting ? assetClearcoatRoughness : 0.11)),
    } : {}),
  }));
  // カーボンの糸の向きの光り方（carbonWeaveAnisotropyForPaint の説明。2026-12-07）
  const weave = physical && detailNormalSlot && profile === 'asset_routing' && kind === 'body'
    ? carbonWeaveAnisotropyForPaint(basePaint, sourceBoundPaint || partPaint ? finishLook : null) : null;
  if (weave) {
    // マスクは three.js の光り方の向きの画像の口（anisotropyMap）で渡す（UV・繰り返しは画像の channel・repeat）。
    // 中身の読み方は installPaintCarbonWeave で差し替える。
    material.anisotropy = weave.strength;
    material.anisotropyMap = weave.texture;
  }
  const shaderConstant = value => Number(Number(value).toFixed(6));
  uniforms.lo4ConstBaseRoughness = { value: shaderConstant(assetBaseRoughness) };
  uniforms.lo4ConstBaseMetalness = { value: shaderConstant(assetBaseMetalness) };
  uniforms.lo4ConstIndirectScale = { value: shaderConstant(assetIndirectSpecularScale * assetBaseExposureEnvScale) };
  uniforms.lo4ConstGlancingFlopPower = { value: shaderConstant(assetGlancingFlopPower) };
  uniforms.lo4ConstGlancingResponse = { value: shaderConstant(assetGlancingResponseStrength) };
  uniforms.lo4ConstFlakeResponse = { value: shaderConstant(assetFlakeResponseStrength) };
  const automotiveLightBlock = assetIndirectSpecularScale !== 1.0 || assetBaseExposureEnvScale !== 1.0
    || assetGlancingResponseStrength > 0.0 || assetFlakeResponseStrength > 0.0;
  // 粒と照明のブロックを使うかは uniform で渡す（2026-11-20）。シェーダーの文には両方の塊を常に入れ、使わない材質は
  // uniform の条件で塊を飛ばす（以前の「塊を入れない」と同じ計算になる）。ペイントの仕上げごとに別のシェーダーを
  // 作り直していた（新しいペイントの差し替えで 1 つ 300〜450 ms）。
  uniforms.lo4FlakeEnabled = { value: flakeLayer ? 1.0 : 0.0 };
  uniforms.lo4AutomotiveLight = { value: automotiveLightBlock ? 1.0 : 0.0 };
  uniforms.lo4FinishRmaoMap = { value: finishLook.rmao };
  uniforms.lo4FinishRmaoEnabled = { value: finishLook.rmao ? 1.0 : 0.0 };
  uniforms.lo4FinishRoughnessShift = { value: finishLook.roughnessShift };
  // 色の入力の無い模様の仕上げは、模様の画像の色そのもの（記録・車体の色を掛けない）
  if (finishLook.selfColored) material.color.setHex(0xffffff);
  // 開く部品の「開いた姿勢 → 閉じた姿勢」の行列（すべての材質で同じ物を共有する。2026-12-07）
  uniforms.lo4OpenPartClosed = OPEN_PART_CLOSED_UNIFORM;
  material.userData.lo4Uniforms = uniforms;
  material.userData.lo4BaseClearcoatScaleHomeSoft = baseClearcoatScaleHomeSoft;
  material.userData.lo4MaterialMode = `${profile}-section-aware-v2`;
  // 塗装の仕上げの数値（地の塗装・部品の仕上げでペイントごとに変わる）は、シェーダーの文に埋め込まず uniform で
  // 渡す（2026-11-20、FH6 に近づける案 ③）。以前は文に埋め込んだため数値ごとに別のシェーダーになり、新しいペイント
  // のたびにシェーダーを作り直していた（0.15〜0.35 秒）。uniform の値は、以前の文の数値と同じく小数 6 桁に丸めて
  // から渡す（GLSL が文の数値を読んだときと同じ float の値になる）。Three.js は鍵が同じならシェーダーを共有し、
  // uniform は材質ごとに持つ。鍵には、シェーダーの文の形を変えるもの（反射の強さのブロックを入れるか）だけを入れる。
  // 2026-11-20：粒と照明のブロックは uniform にしたので鍵から外した。細かい凹凸の塊と法線のテクスチャは、資源の割り当て
  // でガラスでないときに常に入れ、有無は uniform で渡す（v10）。
  // カーボンの糸の向きの光り方（weave。2026-12-07）は three.js の anisotropy でシェーダーの形が変わるので鍵に入れる。
  material.customProgramCacheKey = () => `lo4fh6-${profile}-v10:${kind}:${directUv ? 1 : 0}:${glassMode}:${detailNormalSlot ? 1 : 0}${weave ? ':weave' : ''}`;
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader.replace(
      '#include <common>',
      `#include <common>
      ${directUv ? 'attribute vec2 uv3;' : ''}
      ${OPEN_PART_VERTEX_DECLARATIONS}
      varying vec2 lo4AtlasUv;
      varying vec3 lo4WorldNormal;
      varying vec3 lo4WorldPosition;
      varying vec3 lo4PaintNormal;
      varying vec3 lo4PaintPosition;`
    ).replace(
      '#include <worldpos_vertex>',
      `#include <worldpos_vertex>
      lo4AtlasUv = ${directUv ? 'vec2(uv3.x * 0.5, uv3.y)' : 'vec2(0.0)'};
      lo4WorldPosition = (modelMatrix * vec4(transformed, 1.0)).xyz;
      lo4WorldNormal = normalize(mat3(modelMatrix) * normal);
      // 開く部品：模様・ラメ・切り欠きは閉じた姿勢の座標で引く（2026-12-07。動かない部品は単位の行列）
      mat4 lo4Closed = lo4OpenPartClosedMatrix();
      lo4PaintPosition = (lo4Closed * vec4(lo4WorldPosition, 1.0)).xyz;
      lo4PaintNormal = normalize(mat3(lo4Closed) * lo4WorldNormal);`
    );
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <common>',
      `#include <common>
      uniform sampler2D paintMap;
      uniform float lo4ConstBaseRoughness;
      uniform float lo4ConstBaseMetalness;
      uniform float lo4ConstIndirectScale;
      uniform float lo4ConstGlancingFlopPower;
      uniform float lo4ConstGlancingResponse;
      uniform float lo4ConstFlakeResponse;
      uniform float lo4FlakeEnabled;
      uniform float lo4AutomotiveLight;
      uniform float lo4ClearcoatEnabled;
      uniform float lo4DetailNormalEnabled;
      uniform sampler2D lo4FinishRmaoMap;
      uniform float lo4FinishRmaoEnabled;
      uniform float lo4FinishRoughnessShift;
      uniform sampler2D maskMap0;
      uniform sampler2D maskMap1;
      uniform sampler2D maskMap2;
      uniform vec4 sourceRegions[${SECTION_COUNT}];
      uniform vec4 paintRegions[${SECTION_COUNT}];
      uniform vec3 sideFacing[${SECTION_COUNT}];
      uniform float enabledSlots[${SECTION_COUNT}];
      uniform float meshAllowedSlots[${SECTION_COUNT}];
      uniform float meshProjectionSlots[${SECTION_COUNT}];
      uniform vec4 projectionAxis[${SECTION_COUNT}];
      uniform vec2 projectionMinimum[${SECTION_COUNT}];
      uniform vec2 projectionMaximum[${SECTION_COUNT}];
      uniform vec4 projectionMaskRegion[${SECTION_COUNT}];
      uniform float useDirectUv;
      uniform float lo4LiverySaturation;
      uniform float lo4LiveryBrightness;
      uniform float lo4LiveryContrast;
      uniform float lo4LiveryWarmChroma;
      uniform float lo4LiveryWarmDensity;
      uniform float lo4LiveryPinkRedGain;
      uniform float lo4LiveryPinkBlueGain;
      uniform float lo4BaseClearcoatScale;
      uniform vec3 lo4FlakeColor;
      uniform float lo4FactoryEnabled;
      uniform vec3 lo4FactoryPaintColor;
      uniform vec3 lo4FactoryFlakeColor;
      uniform float lo4FactoryCoverage;
      uniform float lo4FactoryFlakeRoughness;
      uniform vec2 lo4FactoryScaleRange;
      uniform float lo4FlopEnabled;
      uniform float lo4MetalAmbientFloor;
      uniform vec3 lo4FlopColor;
      uniform float lo4FlopStrength;
      uniform float lo4FlopPower;
      uniform float lo4FlakeFraction;
      uniform float lo4FlakeStrength;
      uniform float lo4FlakeRoughness;
      uniform float lo4FlakeDensity;
      uniform float lo4FlakeTilt;
      uniform float lo4FlakeTint;
      uniform float lo4FlakeFlopEnabled;
      uniform vec3 lo4FlakeFlopColor;
      uniform float lo4FlakeFlopPower;
      uniform float lo4FlakeAnisoAmount;
      uniform float lo4FlakeAnisoGate;
      uniform float lo4FlakeAnisoGain;
      // ラメの色（見る角度で 2 色目へ移る材質は、地の色と同じ重みで移す。原本の式）。
      vec3 lo4FlakeColorAt(float ndotv) {
        if (lo4FlakeFlopEnabled < 0.5) return lo4FlakeColor;
        return mix(lo4FlakeFlopColor, lo4FlakeColor, pow(smoothstep(0.0, 1.0, clamp(ndotv, 0.0, 1.0)), lo4FlakeFlopPower));
      }
      float lo4FlakeHash(vec3 p) {
        p = fract(p * 0.1031);
        p += dot(p, p.zyx + 31.32);
        return fract((p.x + p.y) * p.z);
      }
      uniform vec4 lo4GlassAlphaProfile;
      uniform float lo4GlassDefaultAlpha;
      uniform vec4 lo4WheelArchCenters[4];
      uniform float lo4WheelArchHalfWidths[4];
      uniform int lo4WheelArchEnabled;
      varying vec2 lo4AtlasUv;
      varying vec3 lo4WorldNormal;
      varying vec3 lo4WorldPosition;
      varying vec3 lo4PaintNormal;
      varying vec3 lo4PaintPosition;
      float lo4LiveryCoverage = 0.0;
      float lo4HasSelectedSlot = 0.0;

      float lo4SlotCoverage(int slot, vec4 page0, vec4 page1, vec4 page2) {
        if (slot == 0) return page0.r;
        if (slot == 1) return page0.g;
        if (slot == 2) return page0.b;
        if (slot == 3) return page0.a;
        if (slot == 4) return page1.r;
        if (slot == 5) return page1.g;
        if (slot == 6) return page1.b;
        if (slot == 7) return page1.a;
        if (slot == 8) return page2.r;
        if (slot == 9) return page2.g;
        return page2.b;
      }

      float lo4AxisComponent(vec3 value, float axis) {
        if (axis < 0.5) return value.x;
        if (axis < 1.5) return value.y;
        return value.z;
      }

      ${isGlass ? `float lo4GlassBaseAlpha(float slot) {
        if (slot > 5.5 && slot < 6.5) return lo4GlassAlphaProfile.x;
        if (slot > 6.5 && slot < 7.5) return lo4GlassAlphaProfile.y;
        if (slot > 7.5 && slot < 8.5) return lo4GlassAlphaProfile.z;
        if (slot > 8.5 && slot < 10.5) return lo4GlassAlphaProfile.w;
        return lo4GlassDefaultAlpha;
      }` : ''}

      vec4 lo4SampleLivery(vec3 normalValue, vec3 worldPositionValue, out float selectedSlot) {
        float bestCoverage = 0.0;
        float bestFacing = -1.0;
        int bestSlot = -1;
        vec2 bestAtlasUv = lo4AtlasUv;
        ${directUv ? `vec4 directPage0 = texture2D(maskMap0, lo4AtlasUv);
        vec4 directPage1 = texture2D(maskMap1, lo4AtlasUv);
        vec4 directPage2 = texture2D(maskMap2, lo4AtlasUv);` : ''}
        for (int slot = 0; slot < ${SECTION_COUNT}; ++slot) {
          if (
            enabledSlots[slot] < 0.5
            || meshAllowedSlots[slot] < 0.5
            || dot(sideFacing[slot], normalValue) <= 0.0
          ) continue;
          vec2 candidateUv = lo4AtlasUv;
          if (useDirectUv < 0.5) {
            if (meshProjectionSlots[slot] < 0.5) continue;
            vec4 axis = projectionAxis[slot];
            vec2 minimum = projectionMinimum[slot];
            vec2 range = projectionMaximum[slot] - minimum;
            if (range.x <= 0.000001 || range.y <= 0.000001) continue;
            vec2 axisValue = vec2(
              lo4AxisComponent(worldPositionValue, axis.x) * axis.z,
              lo4AxisComponent(worldPositionValue, axis.y) * axis.w
            );
            vec2 normalized = (axisValue - minimum) / range;
            vec4 maskRegion = projectionMaskRegion[slot];
            candidateUv = vec2(
              mix(maskRegion.x, maskRegion.y, normalized.x),
              mix(maskRegion.z, maskRegion.w, normalized.y)
            );
          }
          if (
            candidateUv.x < 0.0 || candidateUv.x > 1.0
            || candidateUv.y < 0.0 || candidateUv.y > 1.0
          ) continue;
          vec4 page0 = ${directUv ? 'directPage0' : 'texture2D(maskMap0, candidateUv)'};
          vec4 page1 = ${directUv ? 'directPage1' : 'texture2D(maskMap1, candidateUv)'};
          vec4 page2 = ${directUv ? 'directPage2' : 'texture2D(maskMap2, candidateUv)'};
          float candidate = lo4SlotCoverage(slot, page0, page1, page2);
          if (candidate <= 0.5) continue;
          float facing = dot(sideFacing[slot], normalValue);
          bool better = useDirectUv >= 0.5
            ? candidate > bestCoverage
            : facing >= bestFacing;
          if (better) {
            bestCoverage = candidate;
            bestFacing = facing;
            bestSlot = slot;
            bestAtlasUv = candidateUv;
          }
        }
        selectedSlot = float(bestSlot);
        vec4 decal = vec4(0.0);
        if (bestSlot >= 0 && bestCoverage > 0.5) {
          vec4 source = sourceRegions[bestSlot];
          vec2 sourceSize = source.zw - source.xy;
          if (sourceSize.x > 0.000001 && sourceSize.y > 0.000001) {
            vec2 sectionUv = clamp((bestAtlasUv - source.xy) / sourceSize, 0.0, 1.0);
            vec4 paint = paintRegions[bestSlot];
            vec2 paintUv = mix(paint.xy, paint.zw, sectionUv);
            decal = texture2D(paintMap, paintUv);
            // r104：Horizon Home Softの表示調整。原本Atlasは変更せず、
            // 線形光空間でのViewer表示補正のみを行う。
            // r100は中立黒のコントラストを確立。r101は彩度に応じて暖色・ピンクを強調。
            // r102はXbox参照の花弁・髪・肌の彩度と金属的な余白反射、
            // 側窓の透過度を踏まえて強調値を再調整した研究履歴。
            float lo4LiveryLuma = dot(decal.rgb, vec3(0.2126, 0.7152, 0.0722));
            float lo4LiveryChroma = max(max(decal.r, decal.g), decal.b) - min(min(decal.r, decal.g), decal.b);
            float lo4WarmBias = max(decal.r - decal.g, min(decal.r, decal.b) - decal.g);
            float lo4WarmWeight = smoothstep(0.015, 0.20, lo4WarmBias) * smoothstep(0.02, 0.32, lo4LiveryChroma);
            float lo4AdaptiveSaturation = lo4LiverySaturation * mix(1.0, lo4LiveryWarmChroma, lo4WarmWeight);
            vec3 lo4LiveryColor = mix(vec3(lo4LiveryLuma), decal.rgb, lo4AdaptiveSaturation);
            lo4LiveryColor = (lo4LiveryColor - vec3(0.5)) * lo4LiveryContrast + vec3(0.5);
            // r104：r103の彩度を維持し、高彩度ピンクをXbox参照の暗めの赤紫へ寄せる。
            // 高彩度の暖色画素に限り赤を少し抑えて青を増やし、
            // 肌・中立白・黒への影響を極力避ける。
            float lo4PinkWeight = lo4WarmWeight * smoothstep(0.05, 0.28, lo4LiveryChroma);
            lo4LiveryColor *= mix(1.0, lo4LiveryWarmDensity, lo4WarmWeight);
            lo4LiveryColor.r *= mix(1.0, lo4LiveryPinkRedGain, lo4PinkWeight);
            lo4LiveryColor.b *= mix(1.0, lo4LiveryPinkBlueGain, lo4PinkWeight);
            // r277：Home Softの調整を強くする前に原作者の暗部色を保全する。
            // 旧線形光のコントラスト基準0.5では暗い暖色・中立色が黒や赤寄りに潰れ、
            // FH6原本にある金色・オリーブ色の区別が失われ得た。
            // 深い暗部は原本のままとし、中間調でのみr104の表示調整へ移行する。
            float lo4LiveryGradeStrength = smoothstep(0.055, 0.20, lo4LiveryLuma);
            vec3 lo4LiveryGraded = clamp(lo4LiveryColor * lo4LiveryBrightness, 0.0, 1.0);
            decal.rgb = mix(decal.rgb, lo4LiveryGraded, lo4LiveryGradeStrength);
            decal.a *= bestCoverage;
          }
        }
        return decal;
      }`
    ).replace(
      '#include <map_fragment>',
      `#include <map_fragment>
      ${kind === 'body' ? `// r271：車体の外側の裏の面と、GameDB で範囲を決めたホイールの開口の内側を断る。DoubleSide は保つ
      // 巻き方向への耐性を保つラスタライズ処理。
      // Wheel Archから裏面の外板Base Paint／Liveryが露出するのを防ぐ。
      if (!gl_FrontFacing) discard;
      for (int lo4Wheel = 0; lo4Wheel < 4; ++lo4Wheel) {
        if (lo4Wheel >= lo4WheelArchEnabled) break;
        vec4 arch = lo4WheelArchCenters[lo4Wheel];
        vec3 delta = lo4PaintPosition - arch.xyz;
        if (length(delta.yz) < arch.w && abs(delta.x) < lo4WheelArchHalfWidths[lo4Wheel]) discard;
      }` : ''}
      float lo4SelectedSlot = -1.0;
      vec4 lo4Decal = lo4SampleLivery(normalize(lo4PaintNormal), lo4PaintPosition, lo4SelectedSlot);
      ${isGlass ? `if (!gl_FrontFacing || ${disableGlassLivery ? 'true' : 'false'}) lo4Decal.a = 0.0;` : ''}
      lo4LiveryCoverage = clamp(lo4Decal.a, 0.0, 1.0);
      lo4HasSelectedSlot = lo4SelectedSlot >= 0.0 ? 1.0 : 0.0;
      ${assetRouting && kind === 'body' ? '// 2 色の仕上げ：見る角度が浅いほど 2 色目へ（ステッカーの下）。\n      float lo4FlopNdotV = abs(dot(normalize(lo4WorldNormal), normalize(cameraPosition - lo4WorldPosition)));\n      if (lo4FlopEnabled > 0.5) { diffuseColor.rgb = mix(diffuseColor.rgb, lo4FlopColor, clamp(lo4FlopStrength * (1.0 - pow(smoothstep(0.0, 1.0, lo4FlopNdotV), lo4FlopPower)), 0.0, 1.0)); }\n      // ラメの細かい粒の平均の色を地の色に混ぜる（ステッカーの下）。ラメの色も角度で 2 色目へ移る。粒を使わない材質は飛ばす。\n      if (lo4FlakeEnabled > 0.5) diffuseColor.rgb = mix(diffuseColor.rgb, lo4FlakeColorAt(lo4FlopNdotV), lo4FlakeTint);' : ''}
      diffuseColor.rgb = mix(diffuseColor.rgb, lo4Decal.rgb, lo4Decal.a);
      ${reflectionOnly && !isGlass ? 'diffuseColor.rgb = vec3(0.0);' : ''}
      ${isGlass ? `// 窓の模様の色（2026-12-09）：原本の窓のシェーダー（car_window の画素の段）は、模様の色（覆う割合で割った色）を
      // 窓の面の色へ、覆う割合の 6.667 倍（0.15 で全部）で混ぜ、不透明度は別に覆う割合を足す。半透明の層も層の色のまま
      // 見え、窓の暗い色と混ざって暗くならない（今までは覆う割合でそのまま混ぜていた）。
      diffuseColor.rgb = mix(diffuseColor.rgb, lo4Decal.rgb, clamp(lo4Decal.a * ${WINDOW_LIVERY_COLOR_GAIN_GLSL}, 0.0, 1.0));
      // 窓の縁（見る角度が浅い所）ほど不透明に寄せる（割合 0.35。ペイントによらない定数。2026-11-29）
      float lo4GlassEdge = pow(1.0 - abs(dot(normalize(lo4WorldNormal), normalize(cameraPosition - lo4WorldPosition))), 2.0);
      diffuseColor.a = mix(mix(lo4GlassBaseAlpha(lo4SelectedSlot), 1.0, lo4GlassEdge * 0.35), 1.0, lo4Decal.a);` : ''}`
    );
    if (detailNormalSlot) {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <normal_fragment_maps>',
        `vec3 lo4NormalBeforeDetail = normal;
        // 凹凸の無いペイント（平らなテクスチャを渡している）は塊を飛ばす（法線は凹凸の前のまま。2026-11-20）。
        if (lo4DetailNormalEnabled > 0.5) {
          #include <normal_fragment_maps>
          // r183：実行時のDetail Normalは露出したBase材質を表す。
          // Liveryで覆われた画素は幾何Normalを使い、
          // Carbon／Brushedの模様が不透明Vinylに透けて現れないようにする。
          float lo4DetailNormalExposure = lo4HasSelectedSlot * (1.0 - lo4LiveryCoverage);
          normal = normalize(mix(lo4NormalBeforeDetail, normal, lo4DetailNormalExposure));
        }`
      );
    }
    if (assetRouting && kind === 'body') {
      // 工場出荷色の 2 つの層（basePaintFactoryMetalLayer の説明）。ステッカーで覆われた所は今までの値のまま。
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <lights_physical_fragment>',
        `#include <lights_physical_fragment>
        if (lo4FactoryEnabled > 0.5) {
          float lo4FactoryWeight = 1.0 - lo4HasSelectedSlot * lo4LiveryCoverage;
          float lo4FactoryC = lo4FactoryCoverage;
          vec3 lo4FactoryLuma = vec3(0.2126, 0.7152, 0.0722);
          float lo4FactoryAverage = dot(mix(lo4FactoryPaintColor, lo4FactoryFlakeColor, lo4FactoryC), lo4FactoryLuma);
          float lo4FactoryScale = clamp(dot(diffuse, lo4FactoryLuma) / max(lo4FactoryAverage, 0.0001),
            lo4FactoryScaleRange.x, lo4FactoryScaleRange.y);
          vec3 lo4FactoryPaint = lo4FactoryPaintColor;
          vec3 lo4FactoryFlake = lo4FactoryFlakeColor;
          if (lo4FlopEnabled > 0.5) {
            float lo4FactoryFlopWeight = pow(smoothstep(0.0, 1.0, lo4FlopNdotV), lo4FlopPower);
            lo4FactoryPaint = mix(lo4FlopColor, lo4FactoryPaint, lo4FactoryFlopWeight);
            lo4FactoryFlake = mix(lo4FlopColor, lo4FactoryFlake, lo4FactoryFlopWeight);
          }
          material.diffuseContribution = mix(material.diffuseContribution,
            lo4FactoryScale * (1.0 - lo4FactoryC) * lo4FactoryPaint, lo4FactoryWeight);
          material.diffuseColor = mix(material.diffuseColor, min(lo4FactoryScale * lo4FactoryFlake, vec3(1.0)), lo4FactoryWeight);
          material.metalness = mix(material.metalness, lo4FactoryC, lo4FactoryWeight);
          material.specularColorBlended = mix(material.specularColor, material.diffuseColor, material.metalness);
          material.roughness = mix(material.roughness, min(1.0, lo4FactoryFlakeRoughness + geometryRoughness),
            lo4FactoryWeight * lo4FactoryC);
        }`
      );
    }
    if (isGlass) {
      // 模様の無い窓の面は、光で拡散して明るくならない（2026-12-09）。原本の窓のシェーダー（car_window）は、
      // 模様の無い所の不透明度がほぼ 0（0.005 と汚れの分）で、窓は通る光の色（GlassColor）と映り込みで見え、地の色を
      // 光で照らす量は模様の覆う割合に比例する。今までは窓の地の色（明るい窓の色の記録では明るい色）を光で照らして
      // いたので、2003 Celica（295、窓の記録 #35b2a5）の屋根の窓 glassT・後ろの窓が明るい青緑の板に見え、ゲームの
      // 黒に近い窓（利用者の画像。屋根の窓の明るさ 15/255、車体 150/255）と違っていた。直接・間接の拡散を模様の覆う
      // 割合で掛ける（模様の所は今までどおり照らす）。映り込み（鏡面）と不透明度は今までどおり。
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <lights_fragment_end>',
        `#include <lights_fragment_end>
        reflectedLight.directDiffuse *= lo4LiveryCoverage;
        reflectedLight.indirectDiffuse *= lo4LiveryCoverage;`
      );
    }
    if (assetRouting && !isGlass) {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <lights_physical_fragment>',
        `#include <lights_physical_fragment>
        #ifdef USE_CLEARCOAT
          // r104：AluminumPolishedはRoughness=0、Metalness=1へ既に解決される。
          // r102のRoughness／Metalness下限・上限は対象参照に影響しなかった。
          // 選択面の露出Base Paintだけで白い非金属Clearcoatを減らし、
          // 下地の金属ピンク反射を優先する。
          float lo4BasePaintExposure = lo4HasSelectedSlot * (1.0 - lo4LiveryCoverage);
          material.clearcoat *= mix(1.0, lo4BaseClearcoatScale, lo4BasePaintExposure);
          // 上塗りの無い仕上げは強さを 0 にする（three.js には 0 より大きい値を渡している。2026-11-20）。
          material.clearcoat *= lo4ClearcoatEnabled;
        #endif`
      ).replace(
        '#include <roughnessmap_fragment>',
        `#include <roughnessmap_fragment>
        // r56：原本Assetの割当研究。
        // 証拠付き候補がある場合、Baseの応答をGameDBで解決したPaint材質から取得する。
        // FH6原本にはLivery RMAOのR=254/255、Roughness_Shift=-0.85がある。
        float lo4AssetBaseRoughness = lo4ConstBaseRoughness;
        // 仕上げの光り方の画像（R＝粗さ＋Roughness_Shift、G＝金属度。Damascus・亜鉛めっき等。2026-11-29）
        float lo4FinishMetalness = -1.0;
        #ifdef USE_MAP
        if (lo4FinishRmaoEnabled > 0.5) {
          vec4 lo4FinishRmao = texture2D(lo4FinishRmaoMap, vMapUv);
          lo4AssetBaseRoughness = clamp(lo4FinishRmao.r + lo4FinishRoughnessShift, 0.04, 1.0);
          lo4FinishMetalness = lo4FinishRmao.g;
        }
        #endif
        float lo4AssetLiveryRoughness = clamp((254.0 / 255.0) - 0.85, 0.0, 1.0);
        roughnessFactor = mix(lo4AssetBaseRoughness, lo4AssetLiveryRoughness, lo4LiveryCoverage);`
      ).replace(
        '#include <metalnessmap_fragment>',
        `#include <metalnessmap_fragment>
        // 出荷のペイントの RMAO の G のチャンネルは 0：金属でない候補。
        float lo4AssetBaseMetalness = lo4FinishMetalness >= 0.0 ? lo4FinishMetalness : lo4ConstBaseMetalness;
        metalnessFactor = mix(lo4AssetBaseMetalness, 0.0, lo4LiveryCoverage);`
      ).replace(
        '#include <lights_fragment_end>',
        `#include <lights_fragment_end>
        // 金属の明るさの下限：露出した塗装の金属度に比例して、地の色に掛けた環境光を足す（倍率は METAL_AMBIENT_FLOOR）
        // （磨いた金属が暗い環境だけを映して黒くならないように）。
        reflectedLight.indirectDiffuse += lo4MetalAmbientFloor * metalnessFactor * diffuseColor.rgb
          * lo4HasSelectedSlot * (1.0 - lo4LiveryCoverage);`
      );
      {
        // 照明のブロックは常に文に入れ、使わない材質は uniform の条件で飛ばす（2026-11-20）。塊が使う
        // lo4BasePaintExposure は上塗りがあるときだけ宣言されるので、上塗りがあるときだけ入れる。
        shader.fragmentShader = shader.fragmentShader.replace(
          '#include <lights_fragment_end>',
          `#include <lights_fragment_end>
          #ifdef USE_CLEARCOAT
          if (lo4AutomotiveLight > 0.5) {
          // r180：r176の車体材質応答の増分は露出Base Paintだけに適用する。
          // 材質全体のenvMapIntensityはr175の基準値を保つ。
          // r176のFlake増分は既存のProbe／斜角反射補正と併せ、
          // 以下の範囲制限付きBase専用倍率で表し、Livery画素には作用させない。
          float lo4IndirectScale = mix(1.0, lo4ConstIndirectScale, lo4BasePaintExposure);
          float lo4NdotV = clamp(dot(normalize(geometryNormal), normalize(geometryViewDir)), 0.0, 1.0);
          float lo4GlancingTerm = pow(max(1.0 - lo4NdotV, 0.0), lo4ConstGlancingFlopPower);
          float lo4AutomotiveLift = lo4ConstGlancingResponse * lo4GlancingTerm
            + lo4ConstFlakeResponse * 0.035 * lo4GlancingTerm;
          reflectedLight.indirectSpecular *= lo4IndirectScale * (1.0 + lo4AutomotiveLift * lo4BasePaintExposure);
          }
          #endif`
        );
      }
      if (kind === 'body') {
        // 粒の塊は車体なら常に文に入れ、粒を使わない材質は uniform の条件で飛ばす（2026-11-20）。
        shader.fragmentShader = shader.fragmentShader.replace(
          '#include <aomap_fragment>',
          `#ifdef USE_ENVMAP
          if (lo4FlakeEnabled > 0.5) {
            // ラメの粒：升ごとに粒かどうかと向きを決め、粒の向きで環境の映り込みを足す。
            vec3 lo4FlakeCell = lo4PaintPosition * lo4FlakeDensity;
            vec3 lo4FlakeId = floor(lo4FlakeCell);
            float lo4FlakeFootprint = length(fwidth(lo4FlakeCell));
            float lo4FlakeDetail = 1.0 - smoothstep(0.6, 1.6, lo4FlakeFootprint);
            float lo4FlakeHere = step(lo4FlakeHash(lo4FlakeId), lo4FlakeFraction);
            vec3 lo4FlakeJitter = vec3(
              lo4FlakeHash(lo4FlakeId + 17.17),
              lo4FlakeHash(lo4FlakeId + 41.41),
              lo4FlakeHash(lo4FlakeId + 73.73)) - 0.5;
            vec3 lo4FlakeNormal = normalize(geometryNormal + lo4FlakeJitter * lo4FlakeTilt);
            vec3 lo4FlakeSharp = getIBLRadiance(geometryViewDir, lo4FlakeNormal, lo4FlakeRoughness);
            vec3 lo4FlakeAverage = getIBLRadiance(geometryViewDir, geometryNormal, min(1.0, lo4FlakeRoughness + 0.45));
            vec3 lo4FlakeRadiance = mix(lo4FlakeAverage * lo4FlakeFraction, lo4FlakeSharp * lo4FlakeHere, lo4FlakeDetail);
            // 光る粒は塗装が見えている割合だけ（ペイントで覆われた所は光らない。2026-11-19、Car 2542・3735・3051 の黒い車体）。
            float lo4FlakeExposure = 1.0 - lo4HasSelectedSlot * lo4LiveryCoverage;
            reflectedLight.indirectSpecular += lo4FlakeColorAt(abs(dot(geometryNormal, geometryViewDir))) * lo4FlakeRadiance * lo4FlakeStrength * lo4FlakeExposure;
            // ラメの粒の向きで直接の光を映す（flakeAnisoGlitter の説明。2026-12-06）。粒の傾きを量で割った s だけ、
            // 映り込みの法線を粒の向きへ曲げ、場面の直接の光（平行光）の GGX の映り込みを粒の所に足す。
            #if NUM_DIR_LIGHTS > 0
            float lo4AnisoWeight = lo4FlakeHere * lo4FlakeDetail * lo4FlakeExposure * lo4FlakeAnisoGain;
            if (lo4FlakeAnisoAmount > 0.0 && lo4AnisoWeight > 0.0) {
              vec3 lo4AnisoN = geometryNormal;
              vec3 lo4AnisoT = lo4FlakeNormal - lo4AnisoN * dot(lo4AnisoN, lo4FlakeNormal);
              float lo4AnisoTLength = length(lo4AnisoT);
              float lo4AnisoS = clamp((1.0 - clamp(dot(lo4FlakeNormal, lo4AnisoN), 0.0, 1.0)) / lo4FlakeAnisoAmount, 0.0, 1.0)
                * lo4FlakeAnisoGate;
              vec3 lo4AnisoBent = lo4AnisoTLength > 1e-5
                ? normalize(lo4AnisoT / lo4AnisoTLength * lo4AnisoS + lo4AnisoN * sqrt(max(0.0, 1.0 - lo4AnisoS * lo4AnisoS)))
                : lo4AnisoN;
              float lo4AnisoAlpha = max(0.02, lo4FlakeRoughness * lo4FlakeRoughness);
              float lo4AnisoAlpha2 = lo4AnisoAlpha * lo4AnisoAlpha;
              vec3 lo4AnisoLight = vec3(0.0);
              vec3 lo4AnisoL;
              vec3 lo4AnisoH;
              float lo4AnisoNH;
              float lo4AnisoDen;
              #pragma unroll_loop_start
              for ( int i = 0; i < NUM_DIR_LIGHTS; i ++ ) {
                lo4AnisoL = directionalLights[ i ].direction;
                lo4AnisoH = normalize(lo4AnisoL + geometryViewDir);
                lo4AnisoNH = clamp(dot(lo4AnisoBent, lo4AnisoH), 0.0, 1.0);
                lo4AnisoDen = lo4AnisoNH * lo4AnisoNH * (lo4AnisoAlpha2 - 1.0) + 1.0;
                lo4AnisoLight += directionalLights[ i ].color * clamp(dot(lo4AnisoBent, lo4AnisoL), 0.0, 1.0)
                  * lo4AnisoAlpha2 / (PI * lo4AnisoDen * lo4AnisoDen) * 0.25;
              }
              #pragma unroll_loop_end
              reflectedLight.directSpecular += lo4FlakeColorAt(abs(dot(geometryNormal, geometryViewDir))) * lo4AnisoLight * lo4AnisoWeight;
            }
            #endif
          }
          #endif
          #include <aomap_fragment>`
        );
      }
    }
    if ((reflectionOnly || reflectionBoost) && !isGlass) {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <roughnessmap_fragment>',
        `#include <roughnessmap_fragment>
        // 反射診断では露出Baseの反射を強調し、Livery被覆画素は抑える。
        // 図柄の余白の反射状態を見分けやすくするための表示である。
        float lo4AssetBaseRoughness = lo4ConstBaseRoughness;
        float lo4AssetLiveryRoughness = clamp((254.0 / 255.0) - 0.85, 0.0, 1.0);
        float lo4RoughnessBaseExposure = lo4HasSelectedSlot * (1.0 - lo4LiveryCoverage);
        ${reflectionOnly
          ? 'roughnessFactor = mix(1.0, 0.015, lo4RoughnessBaseExposure);'
          : 'roughnessFactor = mix(lo4AssetLiveryRoughness, min(lo4AssetBaseRoughness, 0.035), lo4RoughnessBaseExposure);'}`
      ).replace(
        '#include <metalnessmap_fragment>',
        `#include <metalnessmap_fragment>
        float lo4AssetBaseMetalness = lo4ConstBaseMetalness;
        float lo4MetalnessBaseExposure = lo4HasSelectedSlot * (1.0 - lo4LiveryCoverage);
        ${reflectionOnly
          ? 'metalnessFactor = mix(0.0, max(lo4AssetBaseMetalness, 0.72), lo4MetalnessBaseExposure);'
          : 'metalnessFactor = mix(0.0, max(lo4AssetBaseMetalness, 0.35), lo4MetalnessBaseExposure);'}`
      );
    }
    if (weave) installPaintCarbonWeave(shader);
    material.userData.lo4CompiledShader = shader;
  };
  return material;
}

// 車体の塗装の道のカーボン（地の塗装・部品ごとの仕上げ・メーカー指定色の項目の材質）の、糸の向きの光り方（2026-12-07）。
// 原本の car_carbonfiber(_user) は AnisoStrength（0.8）で、織り目のマスク（WeaveMask_Texture）の白い升と黒い升で
// 光り方の向きを 90 度回す（部品の道の installCarbonWeave と同じ決まり）。マスクは部品の道の carbon_weave と同じ
// UV の 2 本目・材質の U/V_Tiling（既定 50）で引く（地の塗装は base_paint_material.detail_mask_probe の画像を
// weave_uv_channel・weave_repeat にした物、部品は仕上げの表の weave）。凹凸の画像（1 本目・32）と同じ UV にすると、
// 1 本目の UV の密度が部品で違い、1069 の前のフェンダーで升が 60 画素ほどの大きな市松になった（2026-12-07 の撮影）。
// 遠くでは弱める：升（マスクの 1 繰り返しに 4×4）が画素より小さくなると、向きの切り替えが折り返して粗い市松の塊になる
// （#222 で凹凸の傾きから向きを決めたときに 1069 で出た）。そこで (1) ミップで平均したマスクの濃淡（|2m−1|、升が
// つぶれると 0）と、(2) 1 画素あたりの繰り返しの数（UV の微分）で強さを 0 へ下げる。ステッカーの所は強さ 0。
function carbonWeaveAnisotropyForPaint(paint, partLook) {
  const family = String(paint?.shader_family || '').toLowerCase();
  if (!['car_carbonfiber', 'car_carbonfiber_user'].includes(family)) return null;
  const strength = partLook ? Number(partLook.weaveStrength)
    : Number(paint?.viewer_candidate?.anisotropy_strength ?? paint?.game_material_parameters?.anisotropy_strength);
  const texture = partLook ? partLook.weave : (baseDetailMaskProbeTextures.get('weave') || null);
  if (!texture || !Number.isFinite(strength) || strength <= 0.0) return null;
  return {texture, strength: Math.min(1.0, strength)};
}

// 升の大きさで弱める範囲（1 画素あたりのマスクの繰り返しの数）。升は 1 繰り返しに 4 つなので、0.03 で 1 升 約 8 画素、
// 0.07 で 1 升 約 3.6 画素（1392 のウイングで 1 升 6 画素ほどの所がぎざぎざに見えたので、0.06〜0.15 から狭めた）。
const PAINT_WEAVE_FADE_START = 0.03;
const PAINT_WEAVE_FADE_END = 0.07;
function installPaintCarbonWeave(shader) {
  // three.js の光り方の向きの画像の読み方（rg＝向き、b＝強さ）を、マスクの R で向きを 90 度回す読み方に差し替える
  const anchor = 'vec2 anisotropyV = anisotropyMat * normalize( 2.0 * anisotropyPolar.rg - vec2( 1.0 ) ) * anisotropyPolar.b;';
  if (!THREE.ShaderChunk.lights_physical_fragment.includes(anchor)) throw new Error('カーボンの光り方の向きの文が見つかりません');
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <lights_physical_fragment>', THREE.ShaderChunk.lights_physical_fragment.replace(anchor, `
    float lo4WeaveMask = anisotropyPolar.r;
    vec2 lo4WeaveSpan = max( abs( dFdx( vAnisotropyMapUv ) ), abs( dFdy( vAnisotropyMapUv ) ) );
    float lo4WeaveDetail = ( 1.0 - smoothstep( ${PAINT_WEAVE_FADE_START.toFixed(3)}, ${PAINT_WEAVE_FADE_END.toFixed(3)}, max( lo4WeaveSpan.x, lo4WeaveSpan.y ) ) )
      * abs( 2.0 * lo4WeaveMask - 1.0 ) * lo4HasSelectedSlot * ( 1.0 - lo4LiveryCoverage );
    vec2 anisotropyV = mix( anisotropyVector, vec2( - anisotropyVector.y, anisotropyVector.x ), step( 0.5, lo4WeaveMask ) ) * lo4WeaveDetail;`));
}

function basicSectionAwareMaterial(
  paintTexture,
  maskTextures,
  baseColor,
  kind,
  allowedSides,
  projectionSides,
  projectionBounds,
  directUv,
  transparent = false
) {
  return sectionAwarePbrMaterial(
    paintTexture,
    maskTextures,
    baseColor,
    kind,
    allowedSides,
    projectionSides,
    projectionBounds,
    directUv,
    transparent,
    'basic'
  );
}

function physicalSectionAwareMaterial(
  paintTexture,
  maskTextures,
  baseColor,
  kind,
  allowedSides,
  projectionSides,
  projectionBounds,
  directUv,
  transparent = false
) {
  return sectionAwarePbrMaterial(
    paintTexture,
    maskTextures,
    baseColor,
    kind,
    allowedSides,
    projectionSides,
    projectionBounds,
    directUv,
    transparent,
    'physical'
  );
}

function assetRoutingSectionAwareMaterial(
  paintTexture,
  maskTextures,
  baseColor,
  kind,
  allowedSides,
  projectionSides,
  projectionBounds,
  directUv,
  transparent = false,
  sourceFinish = null
) {
  return sectionAwarePbrMaterial(
    paintTexture,
    maskTextures,
    baseColor,
    kind,
    allowedSides,
    projectionSides,
    projectionBounds,
    directUv,
    transparent,
    'asset_routing',
    sourceFinish
  );
}

function assetRoutingProbeSectionAwareMaterial(profile, paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides, projectionBounds, directUv, transparent = false) {
  return sectionAwarePbrMaterial(
    paintTexture, maskTextures, baseColor, kind, allowedSides, projectionSides,
    projectionBounds, directUv, transparent, profile
  );
}

function assetRoutingR175BaselineSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('asset_routing_r175_baseline', ...args);
}

function carbonDetailUv0ProbeSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('carbon_detail_uv0_probe', ...args);
}

function carbonDetailUv1ProbeSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('carbon_detail_uv1_probe', ...args);
}

function carbonDetailTextureProbeSectionAwareMaterial(profile, _paintTexture, _maskTextures, _baseColor, kind, _allowedSides, _projectionSides, _projectionBounds, _directUv, transparent = false) {
  const texture = kind === 'body' ? detailNormalTextureForProfile(profile) : null;
  const material = trackMaterial(new THREE.MeshBasicMaterial({
    color: texture ? 0xffffff : (kind === 'glass' ? 0x202a31 : 0x24282d),
    map: texture,
    transparent: kind === 'glass' || transparent,
    opacity: kind === 'glass' ? 0.42 : 1.0,
    depthWrite: kind !== 'glass' && !transparent,
    side: THREE.DoubleSide,
    toneMapped: false,
  }));
  material.userData.lo4MaterialMode = `${profile}-raw-normal-texture`;
  return material;
}

function carbonDetailTextureUv0ProbeSectionAwareMaterial(...args) {
  return carbonDetailTextureProbeSectionAwareMaterial('carbon_detail_texture_uv0_probe', ...args);
}

function carbonDetailTextureUv1ProbeSectionAwareMaterial(...args) {
  return carbonDetailTextureProbeSectionAwareMaterial('carbon_detail_texture_uv1_probe', ...args);
}

function carbonMaskTextureProbeSectionAwareMaterial(profile, _paintTexture, _maskTextures, _baseColor, kind, _allowedSides, _projectionSides, _projectionBounds, _directUv, transparent = false) {
  const texture = kind === 'body' ? detailMaskTextureForProfile(profile) : null;
  const material = trackMaterial(new THREE.MeshBasicMaterial({
    color: texture ? 0xffffff : (kind === 'glass' ? 0x202a31 : 0x24282d),
    map: texture,
    transparent: kind === 'glass' || transparent,
    opacity: kind === 'glass' ? 0.42 : 1.0,
    depthWrite: kind !== 'glass' && !transparent,
    side: THREE.DoubleSide,
    toneMapped: false,
  }));
  material.userData.lo4MaterialMode = `${profile}-raw-mask-texture`;
  return material;
}

function carbonMaskTextureUv0ProbeSectionAwareMaterial(...args) {
  return carbonMaskTextureProbeSectionAwareMaterial('carbon_mask_texture_uv0_probe', ...args);
}

function carbonMaskTextureUv1ProbeSectionAwareMaterial(...args) {
  return carbonMaskTextureProbeSectionAwareMaterial('carbon_mask_texture_uv1_probe', ...args);
}

function assetRoutingRoughnessProbeSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('asset_routing_roughness', ...args);
}

function assetRoutingRoughness032ProbeSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('asset_routing_roughness_032', ...args);
}

function assetRoutingRoughness036ProbeSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('asset_routing_roughness_036', ...args);
}

function assetRoutingClearcoatProbeSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('asset_routing_clearcoat', ...args);
}

function assetRoutingIblProbeSectionAwareMaterial(...args) {
  return assetRoutingProbeSectionAwareMaterial('asset_routing_ibl', ...args);
}


function reflectionOnlySectionAwareMaterial(
  paintTexture,
  maskTextures,
  baseColor,
  kind,
  allowedSides,
  projectionSides,
  projectionBounds,
  directUv,
  transparent = false
) {
  return sectionAwarePbrMaterial(
    paintTexture,
    maskTextures,
    baseColor,
    kind,
    allowedSides,
    projectionSides,
    projectionBounds,
    directUv,
    transparent,
    'reflection_only'
  );
}

function reflectionBoostSectionAwareMaterial(
  paintTexture,
  maskTextures,
  baseColor,
  kind,
  allowedSides,
  projectionSides,
  projectionBounds,
  directUv,
  transparent = false
) {
  return sectionAwarePbrMaterial(
    paintTexture,
    maskTextures,
    baseColor,
    kind,
    allowedSides,
    projectionSides,
    projectionBounds,
    directUv,
    transparent,
    'reflection_boost'
  );
}

function calculateProjectionBounds(model, contract) {
  const sections = contract?.sections || [];
  const sectionBySlot = new Map(
    sections.map(section => [Number(section.slot_index), section])
  );
  const bounds = Array.from({ length: SECTION_COUNT }, () => ({
    valid: false,
    minimum: new THREE.Vector2(Infinity, Infinity),
    maximum: new THREE.Vector2(-Infinity, -Infinity),
  }));
  for (const section of sections) {
    const slot = Number(section.slot_index);
    const minimum = section.projection_minimum || [];
    const maximum = section.projection_maximum || [];
    if (
      !Number.isInteger(slot)
      || slot < 0
      || slot >= SECTION_COUNT
      || minimum.length !== 2
      || maximum.length !== 2
      || ![...minimum, ...maximum].map(Number).every(Number.isFinite)
    ) continue;
    bounds[slot].minimum.set(Number(minimum[0]), Number(minimum[1]));
    bounds[slot].maximum.set(Number(maximum[0]), Number(maximum[1]));
    bounds[slot].valid = bounds[slot].maximum.x > bounds[slot].minimum.x
      && bounds[slot].maximum.y > bounds[slot].minimum.y;
  }
  model.updateMatrixWorld(true);
  model.traverse(mesh => {
    if (!mesh.isMesh || mesh.geometry?.getAttribute('uv3')) return;
    const projectionSides = meshProjectionSides(mesh);
    if (!projectionSides) return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    if (!mesh.geometry.boundingBox) return;
    const worldBounds = mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld);
    for (let slot = 0; slot < SECTION_COUNT; slot += 1) {
      const geometrySide = SLOT_GEOMETRY_SIDES[slot];
      if ((projectionSides & (1 << geometrySide)) === 0) continue;
      const axis = sectionBySlot.get(slot)?.projection_axis || [];
      if (axis.length !== 4) continue;
      const target = bounds[slot];
      if (target.valid) continue;
      const axisX = Number(axis[0]);
      const axisY = Number(axis[1]);
      const scaleX = Number(axis[2]);
      const scaleY = Number(axis[3]);
      if (![axisX, axisY, scaleX, scaleY].every(Number.isFinite)) continue;
      const axisMinimumX = axisX === 0 ? worldBounds.min.x : axisX === 1 ? worldBounds.min.y : worldBounds.min.z;
      const axisMaximumX = axisX === 0 ? worldBounds.max.x : axisX === 1 ? worldBounds.max.y : worldBounds.max.z;
      const axisMinimumY = axisY === 0 ? worldBounds.min.x : axisY === 1 ? worldBounds.min.y : worldBounds.min.z;
      const axisMaximumY = axisY === 0 ? worldBounds.max.x : axisY === 1 ? worldBounds.max.y : worldBounds.max.z;
      const x0 = axisMinimumX * scaleX;
      const x1 = axisMaximumX * scaleX;
      const y0 = axisMinimumY * scaleY;
      const y1 = axisMaximumY * scaleY;
      target.minimum.x = Math.min(target.minimum.x, x0, x1);
      target.minimum.y = Math.min(target.minimum.y, y0, y1);
      target.maximum.x = Math.max(target.maximum.x, x0, x1);
      target.maximum.y = Math.max(target.maximum.y, y0, y1);
      target.valid = target.maximum.x > target.minimum.x && target.maximum.y > target.minimum.y;
    }
  });

  const locators = contract?.assembly?.locators || {};
  const front = locators.bumper_front;
  const rear = locators.bumper_rear;
  if (Array.isArray(front) && Array.isArray(rear)) {
    for (const slot of [2, 3, 4]) {
      const axis = sectionBySlot.get(slot)?.projection_axis || [];
      if (
        Number(axis[0]) !== 2
        || !bounds[slot].valid
        || sectionBySlot.get(slot)?.projection_minimum
      ) continue;
      const first = Number(front[2]) * Number(axis[2]);
      const second = Number(rear[2]) * Number(axis[2]);
      if (Number.isFinite(first) && Number.isFinite(second) && Math.abs(first - second) >= 0.5) {
        bounds[slot].minimum.x = Math.min(first, second);
        bounds[slot].maximum.x = Math.max(first, second);
      }
    }
  }
  return bounds;
}

function stableInspectionBounds(model) {
  if (wheelTireInspectionScope) {
    const isolated = new THREE.Box3();
    let visible = 0;
    model.updateMatrixWorld(true);
    model.traverse(mesh => {
      if (!mesh.isMesh || mesh.visible === false || !wheelTireInspectionKeep(mesh, wheelTireInspectionScope)) return;
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
      if (!mesh.geometry.boundingBox) throw new Error('原本Wheel/TireのAABBがありません');
      isolated.union(mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld));
      visible++;
    });
    if (!visible || isolated.isEmpty()) throw new Error('単体Wheel/Tireに可視幾何がありません');
    return isolated;
  }
  const bounds = new THREE.Box3();
  let found = false;
  model.traverse(mesh => {
    if (!mesh.isMesh || mesh.visible === false || mesh.userData?.lo4_stock_part === false) return;
    const category = meshCategory(mesh);
    // 役割の補完を止めた部品（グリルの網・カーボン等、第 1 段で記録を待つ部品）も、今までどおり箱に入れる。
    if (category !== 'paint' && category !== 'glass'
        && !ROLE_RECOVERY_BLOCK_REASONS.has(mesh.userData?.lo4fh6_role_recovery_blocked)) return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    if (!mesh.geometry.boundingBox) return;
    bounds.union(mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld));
    found = true;
  });
  return found ? bounds : new THREE.Box3().setFromObject(model);
}

/**
 * 車輪を含む撮影範囲のみ拡張。従来のpaint/glass境界は照明・床・影の
 * 既定表示に継続使用するため、写真に関係しない描画条件を変えない。
 */
function visibleCarCameraBounds(root, base) {
  const framed = base.clone();
  if (!root || framed.isEmpty()) return framed;
  root.updateMatrixWorld(true);
  let wheelMeshes = 0;
  root.traverse(mesh => {
    if (!mesh.isMesh || mesh.visible === false || mesh.userData?.lo4_stock_part === false) return;
    const part = String(mesh.userData?.lo4_part_type || '');
    if (part !== 'WheelStyle' && part !== 'Tire') return;
    if (!mesh.geometry?.boundingBox) mesh.geometry?.computeBoundingBox();
    if (!mesh.geometry?.boundingBox) return;
    framed.union(mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld));
    wheelMeshes++;
  });
  // 段階に分けた表示で、ホイールとタイヤを後から足す段（first・parts）は、目録の 4 輪の位置とタイヤの寸法から
  // 見込んだ箱で撮影範囲を広げる（全部そろったときに画角が引いて、車が小さく見えるのを防ぐ。2026-11-23）。
  if (!wheelMeshes) {
    const expected = expectedTireBounds(activeVehicleAssembly());
    if (expected) framed.union(expected);
  }
  return framed;
}

// 目録の 4 輪の中心（wheel_centers）とタイヤの半径・幅から見込んだ、4 本のタイヤを囲む箱。足りなければ null。
// 中心の x は GameDB の外側の輪距（ModelFrontTrackOuter 等）の半分なので、タイヤは外側の面がそこにあり、内側へ
// 幅の分だけ伸びるとみる（中心から両側へ半分ずつとみると、全部そろった時より 1〜2% 引いた画角になった）。
function expectedTireBounds(assembly) {
  const centers = assembly?.wheel_centers || {};
  const box = new THREE.Box3();
  for (const name of ['front_left', 'front_right', 'rear_left', 'rear_right']) {
    const center = centers[name];
    const {tireRadius, tireWidth} = wheelAssemblyDimensions(assembly, name);
    if (!Array.isArray(center) || center.length !== 3 || !center.every(v => Number.isFinite(Number(v)))
        || !Number.isFinite(tireRadius) || tireRadius <= 0) return null;
    const [x, y, z] = center.map(Number);
    const width = Number.isFinite(tireWidth) && tireWidth > 0 ? tireWidth : tireRadius * 0.7;
    const inner = x > 0 ? x - width : x < 0 ? x + width : x - width * 0.5;
    const outer = x === 0 ? x + width * 0.5 : x;
    box.union(new THREE.Box3(new THREE.Vector3(Math.min(inner, outer), y - tireRadius, z - tireRadius),
                             new THREE.Vector3(Math.max(inner, outer), y + tireRadius, z + tireRadius)));
  }
  return box.isEmpty() ? null : box;
}

function inspectionFloorY(assembly, fallback) {
  const centers = assembly?.wheel_centers || {};
  const bottoms = [];
  for (const name of ['front_left', 'front_right', 'rear_left', 'rear_right']) {
    const center = centers[name];
    const {tireRadius} = wheelAssemblyDimensions(assembly, name);
    if (!Array.isArray(center) || center.length !== 3 || !Number.isFinite(Number(center[1])) || !Number.isFinite(tireRadius) || tireRadius <= 0) continue;
    bottoms.push(Number(center[1]) - tireRadius);
  }
  return bottoms.length === 4 ? Math.min(...bottoms) : fallback;
}

function frameModel(bounds, preferredDirection = null, preferredUp = null) {
  // 車種共通の左前方サムネイル向き。6方向の手動選択は方向引数を優先。
  const isDefaultThumbnailCamera = preferredDirection === null;
  bounds = displayedVehicleBounds(bounds);  // 車体をひっくり返しているときは回した後の箱（2026-12-07）
  const direction = preferredDirection?.clone()
    || thumbnailCameraDirection((x, y, z) => new THREE.Vector3(x, y, z));
  const framed = frameVisibleCar(camera, bounds, direction, {up: preferredUp});
  controls.target.copy(framed.center);
  controls.minDistance = framed.extent * 0.45;
  controls.maxDistance = framed.extent * 20;
  controls.update();
  // ガレージの壁を出しているとき、車全体が入るこの距離までは壁の外でも許す（keepCameraInGarage）
  garageFramedDistance = camera.position.distanceTo(controls.target);
  homeCamera = camera.position.clone();
  homeTarget = controls.target.clone();
  if (isDefaultThumbnailCamera) {
    // Livery/Stockともこの同一フレームを一括撮影。ブラウザーイベントで適用を確認。
    viewerEvent('thumbnail-camera-default', THUMBNAIL_CAMERA_PRESET_ID, {
      direction:THUMBNAIL_CAMERA_DIRECTION,
      modelCameraPosition:camera.position.toArray(),
      modelCameraTarget:framed.center.toArray(),
      exactXboxThumbnailCameraProven:false,
    });
  }
}

function medianFinite(values) {
  const ordered = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!ordered.length) return NaN;
  const middle = Math.floor(ordered.length * 0.5);
  return ordered.length % 2 ? ordered[middle] : (ordered[middle - 1] + ordered[middle]) * 0.5;
}

function stockWheelStyleFitmentAnchors(root, centers) {
  const required = ['front_left', 'front_right', 'rear_left', 'rear_right'];
  if (!root || !required.every(name => Array.isArray(centers?.[name]) && centers[name].length === 3)) {
    return {};
  }
  root.updateMatrixWorld(true);
  const candidates = Object.fromEntries(required.map(name => [name, []]));
  const frontZ = (Number(centers.front_left[2]) + Number(centers.front_right[2])) * 0.5;
  const rearZ = (Number(centers.rear_left[2]) + Number(centers.rear_right[2])) * 0.5;
  root.traverse(mesh => {
    if (!mesh.isMesh || mesh.visible === false) return;
    if (String(mesh.userData?.lo4_part_type || '') !== 'WheelStyle') return;
    if (meshCategory(mesh) === 'hidden') return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    if (!mesh.geometry.boundingBox) return;
    const bounds = mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld);
    // 変換後のWheel Nodeには左右のInstanceが1つのMeshに同居する場合がある。
    // 車体中心線をまたぐNodeを個別WheelのAnchorとして扱わない。
    if (bounds.min.x < -1e-5 && bounds.max.x > 1e-5) return;
    const size = bounds.getSize(new THREE.Vector3());
    const radial = Math.max(size.y, size.z);
    const radialMinor = Math.min(size.y, size.z);
    // Wheel／Rim程度の大きさを持つ概ね円形の部品だけを基準にする。
    // Badge・Lugや無関係な近傍車体Meshを除き、
    // FH6で使う主WheelStyle Shell／Blur Rimの根拠を保持する。
    if (
      ![size.x, size.y, size.z, radial, radialMinor].every(Number.isFinite)
      || radial < 0.18
      || radial > 0.45
      || radialMinor < radial * 0.80
      || size.x > 0.20
    ) return;
    const center = bounds.getCenter(new THREE.Vector3());
    const side = center.x < 0 ? 'left' : 'right';
    const axle = Math.abs(center.z - frontZ) <= Math.abs(center.z - rearZ) ? 'front' : 'rear';
    const name = `${axle}_${side}`;
    candidates[name].push({
      center,
      radial,
      outboardEdge: side === 'left' ? bounds.min.x : bounds.max.x,
    });
  });

  const anchors = {};
  for (const name of required) {
    const wheelCandidates = candidates[name];
    if (!wheelCandidates.length) continue;
    const maxRadial = Math.max(...wheelCandidates.map(item => item.radial));
    const selected = wheelCandidates.filter(item => item.radial >= maxRadial * 0.95);
    if (selected.length < 2) continue;
    const center = [0, 1, 2].map(axis => medianFinite(selected.map(item => item.center.getComponent(axis))));
    const side = name.endsWith('_left') ? 'left' : 'right';
    const outboardEdge = side === 'left'
      ? Math.min(...selected.map(item => item.outboardEdge))
      : Math.max(...selected.map(item => item.outboardEdge));
    const locator = centers[name].map(Number);
    if (![...center, outboardEdge, ...locator].every(Number.isFinite)) continue;
    // 復元したStock Wheelの証拠を位置基準の周囲に限定する。
    // 原本MIT_LancerEvoIII_95ではX方向に約0.27mの差があり得る一方、
    // Y／Zは近い。より大きな不一致は曖昧な入力として扱う。
    if (
      Math.abs(center[0] - locator[0]) > 0.40
      || Math.abs(center[1] - locator[1]) > 0.15
      || Math.abs(center[2] - locator[2]) > 0.15
      || Math.abs(outboardEdge - center[0]) > 0.20
    ) continue;
    anchors[name] = {
      center,
      outboardEdge,
      evidenceCount: selected.length,
    };
  }

  if (!required.every(name => anchors[name])) return {};
  const symmetric = (
    Math.abs(Math.abs(anchors.front_left.center[0]) - Math.abs(anchors.front_right.center[0])) <= 0.08
    && Math.abs(Math.abs(anchors.rear_left.center[0]) - Math.abs(anchors.rear_right.center[0])) <= 0.08
    && Math.abs(anchors.front_left.center[1] - anchors.front_right.center[1]) <= 0.08
    && Math.abs(anchors.rear_left.center[1] - anchors.rear_right.center[1]) <= 0.08
    && Math.abs(anchors.front_left.center[2] - anchors.front_right.center[2]) <= 0.08
    && Math.abs(anchors.rear_left.center[2] - anchors.rear_right.center[2]) <= 0.08
  );
  if (!symmetric) return {};
  return anchors;
}

function proxyWheelFitmentOffset(positionX, outboardEdge, proxyTireWidth, fallbackOffset) {
  const inwardSign = positionX >= 0 ? -1 : 1;
  const outboardSign = -inwardSign;
  if (![positionX, outboardEdge, proxyTireWidth, fallbackOffset].every(Number.isFinite) || proxyTireWidth <= 0) {
    return fallbackOffset;
  }
  const desiredCenter = outboardEdge - outboardSign * proxyTireWidth * 0.5;
  const derivedOffset = desiredCenter - positionX;
  const movesInboard = derivedOffset * inwardSign > 0;
  if (!movesInboard || Math.abs(derivedOffset) > proxyTireWidth * 0.90) return fallbackOffset;
  return derivedOffset;
}

function stockWheelAssetInventory(root) {
  const inventory = {
    wheelStyleMeshCount: 0,
    tireLikeMeshCount: 0,
    visibleTireLikeMeshCount: 0,
    wheelLikeMeshCount: 0,
    wheelPaintAppliedMeshCount: 0,
    wheelPaintRoutableMeshCount: 0,
    wheelPaintUnroutedMeshCount: 0,
    wheelPaintNoColorMeshCount: 0,
    wheelPaintAppliedGroups: {},
    wheelPaintAppliedColors: {},
    wheelPaintRouteSources: {},
    wheelPaintMaterialTokens: {},
    wheelPaintFinishAppliedMeshCount: 0,
    wheelPaintFinishMaterials: {},
    wheelPaintFinishCandidates: {},
    partTypes: {},
    sampleNames: [],
  };
  if (!root) return inventory;
  root.traverse(mesh => {
    if (!mesh.isMesh) return;
    const partType = String(mesh.userData?.lo4_part_type || '');
    const identity = meshIdentity(mesh);
    const wheelStyle = partType === 'WheelStyle' || wheelStyleEvidenceForMesh(mesh);
    const tireLike = identity.includes('tire') || identity.includes('tyre');
    const wheelLike = wheelStyle || tireLike || identity.includes('wheel') || identity.includes('rim');
    if (wheelStyle) inventory.wheelStyleMeshCount += 1;
    if (tireLike) {
      inventory.tireLikeMeshCount += 1;
      if (mesh.visible !== false && mesh.userData?.lo4_base_visible !== false) inventory.visibleTireLikeMeshCount += 1;
    }
    if (wheelLike) inventory.wheelLikeMeshCount += 1;
    if (wheelStyle) {
      const route = wheelPaintRouteForMesh(mesh);
      const token = String(route?.token || wheelMetadataForMesh(mesh, 'lo4_wheel_material_name') || '-');
      inventory.wheelPaintMaterialTokens[token] = (inventory.wheelPaintMaterialTokens[token] || 0) + 1;
      if (route) {
        inventory.wheelPaintRoutableMeshCount += 1;
        const routedColor = wheelPaintColorForMesh(mesh);
        if (!routedColor) inventory.wheelPaintNoColorMeshCount += 1;
      } else {
        inventory.wheelPaintUnroutedMeshCount += 1;
      }
    }
    if (mesh.userData?.lo4_wheel_paint_applied === true) {
      inventory.wheelPaintAppliedMeshCount += 1;
      const group = String(mesh.userData?.lo4_wheel_paint_group || '');
      const color = String(mesh.userData?.lo4_wheel_paint_color || '');
      const routeSource = String(mesh.userData?.lo4_wheel_paint_route_source || '');
      const finishMaterial = String(mesh.userData?.lo4_wheel_paint_finish_material || '');
      if (group) inventory.wheelPaintAppliedGroups[group] = (inventory.wheelPaintAppliedGroups[group] || 0) + 1;
      if (color) inventory.wheelPaintAppliedColors[color] = (inventory.wheelPaintAppliedColors[color] || 0) + 1;
      if (routeSource) inventory.wheelPaintRouteSources[routeSource] = (inventory.wheelPaintRouteSources[routeSource] || 0) + 1;
      if (finishMaterial) {
        inventory.wheelPaintFinishAppliedMeshCount += 1;
        inventory.wheelPaintFinishMaterials[finishMaterial] = (inventory.wheelPaintFinishMaterials[finishMaterial] || 0) + 1;
        const signature = [
          `R${Number(mesh.userData?.lo4_wheel_paint_finish_roughness).toFixed(2)}`,
          `M${Number(mesh.userData?.lo4_wheel_paint_finish_metalness).toFixed(2)}`,
          `CC${Number(mesh.userData?.lo4_wheel_paint_finish_clearcoat).toFixed(2)}`,
          `CCR${Number(mesh.userData?.lo4_wheel_paint_finish_clearcoat_roughness).toFixed(2)}`,
          `Env${Number(mesh.userData?.lo4_wheel_paint_finish_env_map_intensity).toFixed(2)}`,
        ].join(' ');
        inventory.wheelPaintFinishCandidates[signature] = (inventory.wheelPaintFinishCandidates[signature] || 0) + 1;
      }
    }
    if (partType) inventory.partTypes[partType] = (inventory.partTypes[partType] || 0) + 1;
    if (wheelLike && inventory.sampleNames.length < 24) {
      inventory.sampleNames.push({
        name: String(mesh.name || ''),
        material: String(mesh.material?.name || ''),
        partType,
        stock: mesh.userData?.lo4_stock_part === true,
        visible: mesh.visible !== false,
      });
    }
  });
  return inventory;
}

function gameDerivedWheelStylePieces(root, centers, anchors) {
  const required = ['front_left', 'front_right', 'rear_left', 'rear_right'];
  if (!root || !required.every(name => anchors?.[name])) return {};
  root.updateMatrixWorld(true);
  const candidates = Object.fromEntries(required.map(name => [name, []]));

  // r211：r210はWheel大の円形Meshだけを保全し中心・Ringの位置を揃えたが、
  // Spoke・Hub／Cap・Lugなどの小さなWheelStyle子Meshまで欠落した。
  // 厳密な円形証拠は装着Anchorに限定し、検証済みAnchor付近の
  // Stock WheelStyle／Wheel Face子Meshをグループ化して保持する。
  root.traverse(mesh => {
    if (!mesh.isMesh || mesh.visible === false) return;
    if (meshCategory(mesh) === 'hidden') return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    if (!mesh.geometry.boundingBox) return;
    const bounds = mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld);
    if (bounds.min.x < -1e-5 && bounds.max.x > 1e-5) return;
    const size = bounds.getSize(new THREE.Vector3());
    const center = bounds.getCenter(new THREE.Vector3());
    if (![size.x, size.y, size.z, center.x, center.y, center.z].every(Number.isFinite)) return;

    const partType = String(mesh.userData?.lo4_part_type || '');
    const identity = meshIdentity(mesh);
    const wheelStyle = partType === 'WheelStyle';
    const wheelFaceIdentity = [
      'wheel', 'rim', 'spoke', 'hub', 'center', 'centre', 'cap', 'discface', 'wheelstyle'
    ].some(token => identity.includes(token));
    const fastenerIdentity = ['lug', 'nut', 'bolt', 'stud'].some(token => identity.includes(token));
    const hubIdentity = ['hub', 'center', 'centre', 'cap'].some(token => identity.includes(token));
    const excludedIdentity = [
      'tire', 'tyre', 'brake', 'caliper', 'rotor', 'drum', 'suspension', 'axle', 'shadow'
    ].some(token => identity.includes(token));
    if ((!wheelStyle && !wheelFaceIdentity) || excludedIdentity || fastenerIdentity) return;

    // r213：r212でもNSXの中心に同じ玩具状の5ブロックが現れた。
    // 原因はLug／Nutという名称の一致だけでなく、再構成境界にある
    // 小型中心Cluster自体の識別が曖昧なことと判明した。
    // ゲーム原本由来の外周Rim／Spokeは保持し、明示的なSpoke／Rim名がない
    // 小型中心部品は表示しない。Hub／Cap／Fastenerの厳密な配置は
    // Viewer内で推測せずWheel Scene階層研究で別途確認する。
    const radial = Math.max(size.y, size.z);
    const radialMinor = Math.min(size.y, size.z);
    const outerFaceIdentity = ['rim', 'spoke', 'wheelstyle'].some(token => identity.includes(token));
    if (radial < 0.006 || radial > 0.55 || size.x > 0.28) return;

    // r216：r215の調査で、変換GLBではWheelStyleの階層・識別証拠が平坦化され、
    // 12個の小型WheelStyle Nodeは親なし・wheel_LODS0名・局所平行移動0・倍率1だった。
    // そのため名前に含まれるwheelstyle／spoke／rimだけでは、
    // Hub／Lug Clusterと有効なWheel Faceを安全に区別できない。
    // NSXは1輪につき約0.086×0.101×0.106mの小型Clusterを1つ持ち、
    // r211〜r213で見えた5ブロックの中心と一致する。
    // Converterが詳細な階層・材質情報を保持するまで、
    // 原本由来WheelStyleの半径0.18m以上の幾何だけを表示候補とする。
    if (wheelStyle && radial < 0.18) return;
    if (radial < 0.20 && !outerFaceIdentity) return;
    if (radial < 0.14 && wheelStyle && !identity.includes('spoke') && !identity.includes('rim')) return;

    const side = center.x < 0 ? 'left' : 'right';
    let bestName = null;
    let bestScore = Infinity;
    for (const name of required) {
      if (!name.endsWith(`_${side}`)) continue;
      const anchorCenter = anchors[name].center.map(Number);
      const dx = Math.abs(center.x - anchorCenter[0]);
      const dy = Math.abs(center.y - anchorCenter[1]);
      const dz = Math.abs(center.z - anchorCenter[2]);
      if (dx > 0.22 || dy > 0.18 || dz > 0.18) continue;
      const score = (dx / 0.22) ** 2 + (dy / 0.18) ** 2 + (dz / 0.18) ** 2;
      if (score < bestScore) {
        bestScore = score;
        bestName = name;
      }
    }
    if (!bestName) return;

    const approximatelyCircular = radial >= 0.18
      && radial <= 0.45
      && radialMinor >= radial * 0.80
      && size.x <= 0.20;
    candidates[bestName].push({
      mesh,
      center,
      radial,
      core: wheelStyle && approximatelyCircular,
    });
  });

  const selected = {};
  for (const name of required) {
    const items = candidates[name];
    if (!items.length || !items.some(item => item.core)) continue;
    // 厳密な円形ShellでWheel位置を証明できた場合は、付近のWheelStyle子を優先する。
    // WheelStyle以外の名前由来候補は同じAnchor近くで
    // Wheel Faceの細部として扱える場合のみ残す。
    selected[name] = items;
  }
  return selected;
}

function addGameDerivedWheelFit(root, assembly, variantMode = "") {
  const centers = assembly?.wheel_centers || {};
  const required = ['front_left', 'front_right', 'rear_left', 'rear_right'];
  if (
    !validVehicleAssemblyFormat(assembly)
    || !required.every(name => Array.isArray(centers[name]) && centers[name].length === 3)
    || !required.every(name => {
      const {tireRadius, tireWidth, rimRadius} = wheelAssemblyDimensions(assembly, name);
      return [tireRadius, tireWidth, rimRadius].every(Number.isFinite)
        && tireRadius > 0 && tireWidth > 0 && rimRadius > 0 && rimRadius < tireRadius;
    })
  ) return 0;

  const anchors = stockWheelStyleFitmentAnchors(root, centers);
  if (!required.every(name => anchors[name])) return 0;
  const piecesByWheel = gameDerivedWheelStylePieces(root, centers, anchors);
  if (!required.every(name => Array.isArray(piecesByWheel[name]) && piecesByWheel[name].length)) return 0;

  // r210／r211：Stock SceneのWheel MeshはFH6の有用な幾何を保持するが、
  // 原本階層・変換経路によって無関係なWheel状部品がArchの外に配置され得る。
  // 生のStock Wheel／Tire Nodeは非表示にし、円形WheelStyle Shellを装着証拠として
  // 維持した上で、FH6原本で確定したAnchor近傍のFace細部Clusterを再構成する。
  // 装着済みTire Mesh／半径の根拠が解決するまでは中立代替Tireを残す。
  setStockWheelAssetVisibility(root, false);

  const tireMaterial = trackMaterial(new THREE.MeshStandardMaterial({
    color: 0x1b2026,
    roughness: 0.80,
    metalness: 0.01,
  }));
  const sidewallMaterial = trackMaterial(new THREE.MeshStandardMaterial({
    color: 0x252b33,
    roughness: 0.76,
    metalness: 0.02,
  }));

  const wheelGroup = new THREE.Group();
  wheelGroup.name = `game-derived fitted wheels ${variantMode}`.trim();
  wheelGroup.visible = wheelsVisible;

  for (const name of required) {
    const anchor = anchors[name];
    const exactCenter = centers[name].map(Number);
    const sourceCenter = anchor.center.map(Number);
    const center = assembly?.source === 'local-fh6-gamedb' ? exactCenter : sourceCenter;
    const {tireRadius, tireWidth, rimRadius} = wheelAssemblyDimensions(assembly, name);
    const proxyTireWidth = Math.max(rimRadius * 0.32, tireWidth * 0.72);
    const tubeRadius = (tireRadius - rimRadius) * 0.5;
    const torusRadius = rimRadius + tubeRadius;
    const tireGeometry = new THREE.TorusGeometry(torusRadius, tubeRadius, 18, 64);
    tireGeometry.scale(1, 1, proxyTireWidth / (tubeRadius * 2));
    const sidewallRadius = Math.max(rimRadius * 1.03, tireRadius - tubeRadius * 0.30);
    const sidewallThickness = Math.max(proxyTireWidth * 0.085, rimRadius * 0.028);
    const sidewallGeometry = new THREE.CylinderGeometry(sidewallRadius, sidewallRadius, sidewallThickness, 48, 1, false);
    trackedGeometries.add(tireGeometry);
    trackedGeometries.add(sidewallGeometry);
    const wheel = new THREE.Group();
    wheel.name = `game-derived fitted wheel ${name}`;
    wheel.position.set(...center);
    wheel.userData.lo4_wheel_center_source = assembly?.source === 'local-fh6-gamedb' ? 'local-fh6-gamedb' : 'local-fh6-wheelstyle-center';
    wheel.userData.lo4_wheel_geometry_source = 'local-fh6-wheelstyle-cluster';
    wheel.userData.lo4_wheel_cluster_piece_count = piecesByWheel[name].length;

    const tire = new THREE.Mesh(tireGeometry, tireMaterial);
    tire.rotation.y = Math.PI / 2;
    tire.name = `${wheel.name} neutral tire fallback`;
    wheel.add(tire);

    const outboardSign = center[0] < 0 ? -1 : 1;
    const outerSidewall = new THREE.Mesh(sidewallGeometry, sidewallMaterial);
    outerSidewall.rotation.z = Math.PI / 2;
    outerSidewall.position.x = outboardSign * proxyTireWidth * 0.44;
    outerSidewall.name = `${wheel.name} sidewall outer`;
    wheel.add(outerSidewall);
    const innerSidewall = new THREE.Mesh(sidewallGeometry, sidewallMaterial);
    innerSidewall.rotation.z = Math.PI / 2;
    innerSidewall.position.x = -outboardSign * proxyTireWidth * 0.44;
    innerSidewall.name = `${wheel.name} sidewall inner`;
    wheel.add(innerSidewall);

    for (const item of piecesByWheel[name]) {
      const geometry = item.mesh.geometry.clone();
      geometry.applyMatrix4(item.mesh.matrixWorld);
      geometry.translate(-sourceCenter[0], -sourceCenter[1], -sourceCenter[2]);
      trackedGeometries.add(geometry);
      const fitted = new THREE.Mesh(geometry, item.mesh.material);
      fitted.name = `${wheel.name} ${item.mesh.name || 'WheelStyle'}`;
      fitted.userData = {
        ...item.mesh.userData,
        lo4_game_fit: true,
        lo4_source_wheel_name: name,
      };
      fitted.castShadow = true;
      fitted.receiveShadow = true;
      wheel.add(fitted);
    }
    wheelGroup.add(wheel);
  }
  root.add(wheelGroup);
  inspectionWheelGroups.set(variantMode || String(inspectionWheelGroups.size), wheelGroup);
  inspectionWheels = wheelGroup;
  return required.length;
}

function addNeutralTireFallbacks(root, assembly, variantMode = "", reason = "stock-tire-unavailable") {
  const centers = assembly?.wheel_centers || {};
  const required = ['front_left', 'front_right', 'rear_left', 'rear_right'];
  if (
    !validVehicleAssemblyFormat(assembly)
    || !required.every(name => Array.isArray(centers[name]) && centers[name].length === 3)
  ) return 0;

  const anchors = stockWheelStyleFitmentAnchors(root, centers);
  const tireMaterial = trackMaterial(new THREE.MeshStandardMaterial({
    color: 0x11151a,
    roughness: 0.88,
    metalness: 0.0,
  }));
  const sidewallMaterial = trackMaterial(new THREE.MeshStandardMaterial({
    color: 0x181d23,
    roughness: 0.84,
    metalness: 0.0,
  }));
  const tireGroup = new THREE.Group();
  tireGroup.name = `neutral tire-only fallback ${variantMode}`.trim();
  tireGroup.visible = wheelsVisible;
  tireGroup.userData.lo4_tire_fallback_reason = reason;

  for (const name of required) {
    const {tireRadius, tireWidth, rimRadius} = wheelAssemblyDimensions(assembly, name);
    if (![tireRadius, tireWidth, rimRadius].every(Number.isFinite)
        || tireRadius <= 0 || tireWidth <= 0 || rimRadius <= 0 || rimRadius >= tireRadius) return 0;
    const locator = centers[name].map(Number);
    const anchorPosition = Array.isArray(anchors[name]?.center) && anchors[name].center.length === 3
      ? anchors[name].center.map(Number)
      : locator;
    if (!anchorPosition.every(Number.isFinite)) return 0;
    const proxyTireWidth = Math.max(rimRadius * 0.32, tireWidth * 0.72);
    const tubeRadius = Math.max(0.001, (tireRadius - rimRadius) * 0.5);
    const torusRadius = rimRadius + tubeRadius;
    const tireGeometry = new THREE.TorusGeometry(torusRadius, tubeRadius, 18, 64);
    tireGeometry.scale(1, 1, proxyTireWidth / (tubeRadius * 2));
    const sidewallRadius = Math.max(rimRadius * 1.03, tireRadius - tubeRadius * 0.30);
    const sidewallThickness = Math.max(proxyTireWidth * 0.085, rimRadius * 0.028);
    const sidewallGeometry = new THREE.CylinderGeometry(
      sidewallRadius, sidewallRadius, sidewallThickness, 48, 1, false
    );
    trackedGeometries.add(tireGeometry);
    trackedGeometries.add(sidewallGeometry);

    const wheel = new THREE.Group();
    wheel.name = `neutral tire fallback ${name}`;
    wheel.position.set(...anchorPosition);
    wheel.userData.lo4_wheel_center_source = anchors[name]
      ? 'local-fh6-wheelstyle-center'
      : 'local-fh6-gamedb';

    const tire = new THREE.Mesh(tireGeometry, tireMaterial);
    tire.rotation.y = Math.PI / 2;
    tire.name = `${wheel.name} tread`;
    wheel.add(tire);

    const outboardSign = anchorPosition[0] < 0 ? -1 : 1;
    const outerSidewall = new THREE.Mesh(sidewallGeometry, sidewallMaterial);
    outerSidewall.rotation.z = Math.PI / 2;
    outerSidewall.position.x = outboardSign * proxyTireWidth * 0.44;
    outerSidewall.name = `${wheel.name} sidewall outer`;
    wheel.add(outerSidewall);
    const innerSidewall = new THREE.Mesh(sidewallGeometry, sidewallMaterial);
    innerSidewall.rotation.z = Math.PI / 2;
    innerSidewall.position.x = -outboardSign * proxyTireWidth * 0.44;
    innerSidewall.name = `${wheel.name} sidewall inner`;
    wheel.add(innerSidewall);
    tireGroup.add(wheel);
  }

  root.add(tireGroup);
  inspectionWheelGroups.set(`${variantMode || String(inspectionWheelGroups.size)}:tire-fallback`, tireGroup);
  inspectionWheels = tireGroup;
  viewerEvent('stock-tire-fallback', variantMode || '', {reason, wheelCount: required.length});
  return required.length;
}

function addInspectionWheels(root, assembly, variantMode = "") {
  const centers = assembly?.wheel_centers || {};
  const tireRadius = Number(assembly?.tire_radius);
  const tireWidth = Number(assembly?.tire_width);
  const rimRadius = Number(assembly?.rim_radius);
  const required = ['front_left', 'front_right', 'rear_left', 'rear_right'];
  if (
    !validVehicleAssemblyFormat(assembly)
    || !required.every(name => Array.isArray(centers[name]) && centers[name].length === 3)
    || ![tireRadius, tireWidth, rimRadius].every(Number.isFinite)
    || tireRadius <= 0
    || tireWidth <= 0
    || rimRadius <= 0
    || rimRadius >= tireRadius
  ) {
    return 0;
  }

  const tireMaterial = new THREE.MeshStandardMaterial({
    color: 0x1b2026,
    roughness: 0.80,
    metalness: 0.01,
  });
  const sidewallMaterial = new THREE.MeshStandardMaterial({
    color: 0x252b33,
    roughness: 0.76,
    metalness: 0.02,
  });
  const rimBarrelMaterial = new THREE.MeshStandardMaterial({
    color: 0x68717b,
    roughness: 0.32,
    metalness: 0.78,
  });
  const spokeMaterial = new THREE.MeshStandardMaterial({
    color: 0x9aa3ad,
    roughness: 0.24,
    metalness: 0.88,
  });
  const faceAccentMaterial = new THREE.MeshStandardMaterial({
    color: 0xa5336f,
    roughness: 0.20,
    metalness: 0.92,
  });
  const facePocketMaterial = new THREE.MeshStandardMaterial({
    color: 0x313741,
    roughness: 0.30,
    metalness: 0.36,
  });
  const rimLipMaterial = new THREE.MeshStandardMaterial({
    color: 0xd8dee5,
    roughness: 0.14,
    metalness: 0.96,
  });
  const hubMaterial = new THREE.MeshStandardMaterial({
    color: 0x454c55,
    roughness: 0.34,
    metalness: 0.68,
  });
  const rotorMaterial = new THREE.MeshStandardMaterial({
    color: 0xb4bcc4,
    roughness: 0.42,
    metalness: 0.84,
  });
  const caliperMaterial = new THREE.MeshStandardMaterial({
    color: 0x5b646d,
    roughness: 0.38,
    metalness: 0.24,
  });
  [
    tireMaterial,
    sidewallMaterial,
    rimBarrelMaterial,
    spokeMaterial,
    faceAccentMaterial,
    facePocketMaterial,
    rimLipMaterial,
    hubMaterial,
    rotorMaterial,
    caliperMaterial,
  ].forEach(trackMaterial);

  const proxyTireWidth = Math.max(rimRadius * 0.32, tireWidth * 0.72);
  const proxyInboardOffset = Math.min(proxyTireWidth * 0.32, rimRadius * 0.20);
  const stockFitmentAnchors = stockWheelStyleFitmentAnchors(root, centers);
  const tubeRadius = (tireRadius - rimRadius) * 0.5;
  const torusRadius = rimRadius + tubeRadius;
  const tireGeometry = new THREE.TorusGeometry(torusRadius, tubeRadius, 18, 64);
  tireGeometry.scale(1, 1, proxyTireWidth / (tubeRadius * 2));

  const sidewallRadius = Math.max(rimRadius * 1.03, tireRadius - tubeRadius * 0.30);
  const sidewallThickness = Math.max(proxyTireWidth * 0.085, rimRadius * 0.028);
  const sidewallGeometry = new THREE.CylinderGeometry(
    sidewallRadius,
    sidewallRadius,
    sidewallThickness,
    48,
    1,
    false
  );

  const rimBarrelDepth = proxyTireWidth * 0.64;
  const rimBarrelGeometry = new THREE.CylinderGeometry(
    rimRadius,
    rimRadius,
    rimBarrelDepth,
    48,
    1,
    false
  );
  const rotorRadius = rimRadius * 0.72;
  const rotorGeometry = new THREE.CylinderGeometry(
    rotorRadius,
    rotorRadius,
    Math.max(proxyTireWidth * 0.08, rimRadius * 0.02),
    40,
    1,
    false
  );
  const hubGeometry = new THREE.CylinderGeometry(
    rimRadius * 0.22,
    rimRadius * 0.22,
    proxyTireWidth * 0.62,
    28,
    1,
    false
  );
  const spokeHeight = rimRadius * 0.12;
  const spokeLength = rimRadius * 0.78;
  const spokeDepth = Math.max(proxyTireWidth * 0.16, rimRadius * 0.06);
  const spokeGeometry = new THREE.BoxGeometry(spokeLength, spokeHeight, spokeDepth);
  const faceDiscGeometry = new THREE.CylinderGeometry(
    rimRadius * 0.82,
    rimRadius * 0.82,
    Math.max(proxyTireWidth * 0.08, rimRadius * 0.03),
    40,
    1,
    false
  );
  const facePocketGeometry = new THREE.CylinderGeometry(
    rimRadius * 0.56,
    rimRadius * 0.56,
    Math.max(proxyTireWidth * 0.06, rimRadius * 0.025),
    32,
    1,
    false
  );
  const centerCapGeometry = new THREE.CylinderGeometry(
    rimRadius * 0.15,
    rimRadius * 0.15,
    Math.max(proxyTireWidth * 0.12, rimRadius * 0.05),
    28,
    1,
    false
  );
  const rimLipGeometry = new THREE.TorusGeometry(
    rimRadius * 0.91,
    rimRadius * 0.05,
    12,
    48
  );
  const caliperGeometry = new THREE.BoxGeometry(
    rimRadius * 0.22,
    rimRadius * 0.34,
    Math.max(proxyTireWidth * 0.28, rimRadius * 0.12)
  );
  const lugGeometry = new THREE.CylinderGeometry(
    rimRadius * 0.055,
    rimRadius * 0.055,
    Math.max(proxyTireWidth * 0.12, rimRadius * 0.05),
    14,
    1,
    false
  );

  [
    tireGeometry,
    sidewallGeometry,
    rimBarrelGeometry,
    rotorGeometry,
    hubGeometry,
    spokeGeometry,
    faceDiscGeometry,
    facePocketGeometry,
    centerCapGeometry,
    rimLipGeometry,
    caliperGeometry,
    lugGeometry,
  ].forEach(geometry => trackedGeometries.add(geometry));

  const wheelGroup = new THREE.Group();
  wheelGroup.name = `neutral locator-based inspection wheels ${variantMode}`.trim();
  wheelGroup.visible = wheelsVisible;
  for (const name of required) {
    const locatorPosition = centers[name].map(Number);
    if (!locatorPosition.every(Number.isFinite)) return 0;
    const stockAnchor = stockFitmentAnchors[name];
    const anchorPosition = Array.isArray(stockAnchor?.center) && stockAnchor.center.length === 3
      ? stockAnchor.center.map(Number)
      : locatorPosition;
    const usesStockAnchor = anchorPosition.every(Number.isFinite) && stockAnchor != null;
    const position = usesStockAnchor ? anchorPosition : locatorPosition;
    const wheel = new THREE.Group();
    wheel.name = `inspection wheel ${name}`;
    wheel.position.set(...position);
    wheel.userData.lo4_wheel_center_source = usesStockAnchor
      ? 'local-fh6-wheelstyle-center'
      : 'locator-fallback';

    const wheelAssembly = new THREE.Group();
    wheelAssembly.name = `${wheel.name} fitted proxy`;
    const inwardSign = position[0] >= 0 ? -1 : 1;
    const outboardSign = -inwardSign;
    const fallbackFitmentOffset = inwardSign * proxyInboardOffset;
    const effectiveFallbackFitmentOffset = usesStockAnchor ? 0 : fallbackFitmentOffset;
    const stockOutboardEdge = Number(stockAnchor?.outboardEdge);
    const fitmentOffset = proxyWheelFitmentOffset(
      position[0],
      stockOutboardEdge,
      proxyTireWidth,
      effectiveFallbackFitmentOffset
    );
    wheelAssembly.position.x = fitmentOffset;
    wheelAssembly.userData.lo4_fitment_source = usesStockAnchor && Number.isFinite(stockOutboardEdge)
      ? 'local-fh6-wheelstyle-center-and-edge'
      : 'neutral-proxy-fallback';
    wheel.add(wheelAssembly);

    const tire = new THREE.Mesh(tireGeometry, tireMaterial);
    tire.rotation.y = Math.PI / 2;
    tire.name = `${wheel.name} tire`;
    wheelAssembly.add(tire);

    const outerSidewall = new THREE.Mesh(sidewallGeometry, sidewallMaterial);
    outerSidewall.rotation.z = Math.PI / 2;
    outerSidewall.position.x = proxyTireWidth * 0.44;
    outerSidewall.name = `${wheel.name} sidewall outer`;
    wheelAssembly.add(outerSidewall);

    const innerSidewall = new THREE.Mesh(sidewallGeometry, sidewallMaterial);
    innerSidewall.rotation.z = Math.PI / 2;
    innerSidewall.position.x = -proxyTireWidth * 0.44;
    innerSidewall.name = `${wheel.name} sidewall inner`;
    wheelAssembly.add(innerSidewall);

    const rimBarrel = new THREE.Mesh(rimBarrelGeometry, rimBarrelMaterial);
    rimBarrel.rotation.z = Math.PI / 2;
    rimBarrel.name = `${wheel.name} rim barrel`;
    wheelAssembly.add(rimBarrel);

    const faceDisc = new THREE.Mesh(faceDiscGeometry, spokeMaterial);
    faceDisc.rotation.z = Math.PI / 2;
    faceDisc.position.x = outboardSign * proxyTireWidth * 0.18;
    faceDisc.name = `${wheel.name} face disc`;
    wheelAssembly.add(faceDisc);

    const facePocket = new THREE.Mesh(facePocketGeometry, facePocketMaterial);
    facePocket.rotation.z = Math.PI / 2;
    facePocket.position.x = outboardSign * proxyTireWidth * 0.17;
    facePocket.name = `${wheel.name} face pocket`;
    wheelAssembly.add(facePocket);

    const rimLip = new THREE.Mesh(rimLipGeometry, rimLipMaterial);
    rimLip.rotation.y = Math.PI / 2;
    rimLip.position.x = outboardSign * proxyTireWidth * 0.27;
    rimLip.name = `${wheel.name} rim lip`;
    wheelAssembly.add(rimLip);

    const rotor = new THREE.Mesh(rotorGeometry, rotorMaterial);
    rotor.rotation.z = Math.PI / 2;
    rotor.position.x = outboardSign * proxyTireWidth * 0.08;
    rotor.name = `${wheel.name} brake rotor`;
    wheelAssembly.add(rotor);

    const caliper = new THREE.Mesh(caliperGeometry, caliperMaterial);
    caliper.position.set(
      outboardSign * proxyTireWidth * 0.04,
      rimRadius * 0.48,
      -rimRadius * 0.18,
    );
    caliper.name = `${wheel.name} brake caliper`;
    wheelAssembly.add(caliper);

    for (let spokeIndex = 0; spokeIndex < 5; spokeIndex += 1) {
      const spoke = new THREE.Mesh(spokeGeometry, spokeMaterial);
      const angle = (spokeIndex / 5) * Math.PI * 2;
      const radius = rimRadius * 0.33;
      spoke.position.set(outboardSign * proxyTireWidth * 0.20, Math.cos(angle) * radius, Math.sin(angle) * radius);
      spoke.rotation.x = angle;
      spoke.rotation.z = outboardSign * 0.18;
      spoke.name = `${wheel.name} spoke ${spokeIndex + 1}`;
      wheelAssembly.add(spoke);
    }

    const hub = new THREE.Mesh(hubGeometry, hubMaterial);
    hub.rotation.z = Math.PI / 2;
    hub.position.x = outboardSign * proxyTireWidth * 0.14;
    hub.name = `${wheel.name} hub`;
    wheelAssembly.add(hub);

    const centerCap = new THREE.Mesh(centerCapGeometry, rimLipMaterial);
    centerCap.rotation.z = Math.PI / 2;
    centerCap.position.x = outboardSign * proxyTireWidth * 0.23;
    centerCap.name = `${wheel.name} center cap`;
    wheelAssembly.add(centerCap);

    for (let lugIndex = 0; lugIndex < 5; lugIndex += 1) {
      const lug = new THREE.Mesh(lugGeometry, rimLipMaterial);
      const angle = (lugIndex / 5) * Math.PI * 2 + Math.PI / 5;
      const radius = rimRadius * 0.12;
      lug.rotation.z = Math.PI / 2;
      lug.position.set(outboardSign * proxyTireWidth * 0.22, Math.cos(angle) * radius, Math.sin(angle) * radius);
      lug.name = `${wheel.name} lug ${lugIndex + 1}`;
      wheelAssembly.add(lug);
    }
    wheelGroup.add(wheel);
  }
  root.add(wheelGroup);
  inspectionWheelGroups.set(variantMode || String(inspectionWheelGroups.size), wheelGroup);
  inspectionWheels = wheelGroup;
  return required.length;
}

function paintBindingSurfacesForFilter(filterName) {
  const mapping = {
    front: ['front', 'front_windscreen'],
    back: ['back', 'rear_windscreen'],
    top: ['top', 'top_window'],
    left: ['left', 'left_window'],
    right: ['right', 'right_window'],
  };
  return filterName === 'all' ? null : (mapping[filterName] || [filterName]);
}

function updateFinishInfo(filterName = activeSectionFilter) {
  if (!finishInfo) return;
  const bindings = Array.isArray(renderContract?.paint_bindings) ? renderContract.paint_bindings : [];
  if (!bindings.length) {
    finishInfo.textContent = t('info.finish_unavailable');
    return;
  }
  const surfaces = paintBindingSurfacesForFilter(filterName);
  const selected = surfaces ? bindings.filter(item => surfaces.includes(String(item?.surface || ''))) : bindings;
  const valid = selected.filter(item => Number.isInteger(Number(item?.finish_code_raw)));
  if (!valid.length) {
    finishInfo.textContent = t('info.finish_no_record');
    return;
  }
  if (filterName === 'all') {
    const codes = [...new Set(valid.map(item => Number(item.finish_code_raw)))].sort((a, b) => a - b);
    const base = assetRoutingBasePaint();
    const candidate = basePaintViewerCandidate(base);
    const response = base?.material_name
      ? t('info.base_material', {
          material: base.material_name,
          roughness: Number.isFinite(Number(candidate.roughness)) ? Number(candidate.roughness).toFixed(2) : '-',
          metalness: Number.isFinite(Number(candidate.metalness)) ? Number(candidate.metalness).toFixed(2) : '-',
          env: Number.isFinite(Number(candidate.env_map_intensity)) ? Number(candidate.env_map_intensity).toFixed(2) : '-',
        })
      : '';
    const probe = materialResponseProbe(materialMode);
    const probeInfo = probe.infoKey ? t(probe.infoKey) : '';
    finishInfo.textContent = `${t('info.finish_all', {codes: codes.join(', ')})}${response ? ` · ${response}` : ''}${probeInfo ? ` · ${probeInfo}` : ''}`;
    return;
  }
  finishInfo.textContent = t('info.finish_filtered', {items: valid.map(item => `${item.surface}=${item.finish_code_raw}`).join(' · ')});
}

function updateLayerInfo(filterName = activeSectionFilter) {
  if (!layerInfo) return;
  const diagnostics = renderContract?.paint_layer_diagnostics || {};
  const selectedSurfaces = paintBindingSurfacesForFilter(filterName);
  const names = selectedSurfaces || Object.keys(diagnostics);
  const records = names.map(name => diagnostics[name]).filter(Boolean);
  if (!records.length) {
    layerInfo.textContent = t('info.layer_unavailable');
    return;
  }
  let count = 0;
  let opaque = 0;
  let semi = 0;
  let white = 0;
  for (const record of records) {
    count += Number(record.shape_count || 0);
    opaque += Number(record.alpha?.opaque_255 || 0);
    semi += Number(record.alpha?.semtransparent_1_254 || 0);
    white += Number(record.near_white_opaque_count || 0);
  }
  layerInfo.textContent = t('info.layer_stats', {
    surfaces: names.join(' + '), count, opaque, semi, white,
  });
}

function enabledForFilter(kind, filterName) {
  const enabled = new Float32Array(SECTION_COUNT);
  for (const section of renderContract.sections || []) {
    if (section.kind !== kind) continue;
    if (filterName === 'all' || section.filter === filterName) {
      enabled[Number(section.slot_index)] = 1;
    }
  }
  return enabled;
}

function setSectionFilter(filterName) {
  activeSectionFilter = filterName;
  const bodyFilter = enabledForFilter('body', filterName);
  const glassFilter = enabledForFilter('glass', filterName);
  paintMaterials.forEach(material => {
    const uniforms = material.uniforms || material.userData?.lo4Uniforms;
    if (uniforms?.enabledSlots) uniforms.enabledSlots.value = bodyFilter;
  });
  glassMaterials.forEach(material => {
    const uniforms = material.uniforms || material.userData?.lo4Uniforms;
    if (uniforms?.enabledSlots) uniforms.enabledSlots.value = glassFilter;
  });
  if (sectionFilterSelect) sectionFilterSelect.value = filterName;
  updateFinishInfo(filterName);
  updateLayerInfo(filterName);
  requestRender();
}

function buildVariantRoot(sourceModel, projectionBounds, paintTexture, masks, variantMode) {
  const [mask0, mask1, mask2] = masks;
  const root = sourceModel.clone(true);
  root.name = `inspection variant ${variantMode}`;
  const variantPaintList = [];
  const variantGlassList = [];
  const materialCache = new Map();
  const neutralMaterials = new Map();
  const wheelTextureDrawn = new Set();
  let wheelTextureRetained = 0;
  let wheelStandardMaterialPainted = 0;
  // ホイールの 2 色の仕上げを当てた材質の数（診断）
  let wheelFlopApplied = 0;
  // 凹凸を描くタイヤのメッシュの数（診断）
  let tireReliefApplied = 0;
  let wheelPaintOutputColorUnresolved = 0;
  let wheelPaintOutputColorRouteProven = 0;
  let wheelPaintOutputColorRouteMissing = 0;
  let wheelPaintColorResearchApplied = 0;
  const wheelPaintColorResearchRejected = {};
  // 研究ON時のみMesh UUIDを集め、実onBeforeRender提出UUIDと照合する。
  const wheelResearchAppliedUuids = new Set();
  const wheelLipResearchUuids = new Set();
  const bodyMaterialFactory = variantMode === 'asset_routing'
    ? assetRoutingSectionAwareMaterial
    : variantMode === 'asset_routing_r175_baseline'
      ? assetRoutingR175BaselineSectionAwareMaterial
    : variantMode === 'carbon_detail_uv0_probe'
      ? carbonDetailUv0ProbeSectionAwareMaterial
    : variantMode === 'carbon_detail_uv1_probe'
      ? carbonDetailUv1ProbeSectionAwareMaterial
    : variantMode === 'carbon_detail_texture_uv0_probe'
      ? carbonDetailTextureUv0ProbeSectionAwareMaterial
    : variantMode === 'carbon_detail_texture_uv1_probe'
      ? carbonDetailTextureUv1ProbeSectionAwareMaterial
    : variantMode === 'carbon_mask_texture_uv0_probe'
      ? carbonMaskTextureUv0ProbeSectionAwareMaterial
    : variantMode === 'carbon_mask_texture_uv1_probe'
      ? carbonMaskTextureUv1ProbeSectionAwareMaterial
    : variantMode === 'asset_routing_roughness'
      ? assetRoutingRoughnessProbeSectionAwareMaterial
    : variantMode === 'asset_routing_roughness_032'
      ? assetRoutingRoughness032ProbeSectionAwareMaterial
    : variantMode === 'asset_routing_roughness_036'
      ? assetRoutingRoughness036ProbeSectionAwareMaterial
    : variantMode === 'asset_routing_clearcoat'
      ? assetRoutingClearcoatProbeSectionAwareMaterial
    : variantMode === 'asset_routing_ibl'
      ? assetRoutingIblProbeSectionAwareMaterial
    : variantMode === 'base_paint_direct'
      ? basePaintDirectSectionAwareMaterial
    : variantMode === 'base_paint_mask'
      ? basePaintMaskSectionAwareMaterial
    : variantMode === 'reflection_only'
      ? reflectionOnlySectionAwareMaterial
    : variantMode === 'reflection_boost'
      ? reflectionBoostSectionAwareMaterial
    : variantMode === 'physical'
      ? physicalSectionAwareMaterial
    : variantMode === 'basic'
      ? basicSectionAwareMaterial
      : variantMode === 'decal_alpha'
        ? decalAlphaSectionAwareMaterial
        : variantMode === 'decal_luma'
          ? decalLumaSectionAwareMaterial
          : sectionAwareMaterial;
  const glassMaterialFactory = (variantMode === 'carbon_detail_texture_uv0_probe' || variantMode === 'carbon_detail_texture_uv1_probe' || variantMode === 'carbon_mask_texture_uv0_probe' || variantMode === 'carbon_mask_texture_uv1_probe')
    ? sectionAwareMaterial
    : (variantMode === 'decal_alpha' || variantMode === 'decal_luma' || variantMode === 'base_paint_mask' || variantMode === 'base_paint_direct')
    ? bodyMaterialFactory
    : glassMode === 'flat'
      ? sectionAwareMaterial
      : bodyMaterialFactory;
  const liveryMaterial = (kind, allowedSides, projectionSides, directUv, wheelArchProfile = null, sourceFinish = null,
    windowGlassOriginal = null, stockLivery = null) => {
    const wheelArchKey = kind === 'body' ? String(wheelArchProfile?.key || 'default') : 'none';
    const finishKey = sourceFinish ? ':original-finish:' + sourceFinish.originalMaterialBindingHash : '';
    // 窓の原本の色（windowGlassOriginalForMesh。2026-12-06）は窓の材質ごとに分ける
    const windowKey = kind === 'glass' && windowGlassOriginal
      ? `:window:${windowGlassOriginal.glass_rgba_hex}:${windowGlassOriginal.player_color_switch}` : '';
    // 純正の模様を貼る部品の材質は分ける（2026-12-13）。項目ごとに画像が違うので、画像ごとにも分ける（2026-12-15）
    const stockKey = kind === 'body' && stockLivery?.texture
      ? `:stock-livery:${stockLivery.texture.uuid}:${stockLivery.rmao?.uuid || ''}:${stockLivery.roughnessShift}` : '';
    const key = `${variantMode}:${kind}:${allowedSides}:${projectionSides}:${directUv ? 1 : 0}:${glassMode}:${wheelArchKey}${finishKey}${windowKey}${stockKey}`;
    if (!materialCache.has(key)) {
      const materialFactory = kind === 'glass' ? glassMaterialFactory : bodyMaterialFactory;
      // Base Paintの色は診断用材質応答モードから独立している。
      // 通常の車体表示ではFH6復号値をすべて維持し、
      // 反射専用・明示的な診断表示でのみ上書きする。
      const decodedBodyColor = rgbaHexToColorNumber(assetRoutingBasePaintColorHex(), 0xc7cbd0);
      const normalBasePaintMode = ['asset_routing', 'asset_routing_r175_baseline', 'carbon_detail_uv0_probe', 'carbon_detail_uv1_probe', 'carbon_detail_texture_uv0_probe', 'carbon_detail_texture_uv1_probe', 'carbon_mask_texture_uv0_probe', 'carbon_mask_texture_uv1_probe', 'base_paint_mask', 'reflection_boost', 'physical', 'basic'].includes(variantMode)
        || ['asset_routing_roughness', 'asset_routing_roughness_032', 'asset_routing_roughness_036', 'asset_routing_clearcoat', 'asset_routing_ibl'].includes(variantMode);
      const routedBodyColor = variantMode === 'base_paint_direct'
        ? decodedBodyColor
        : normalBasePaintMode
          ? homeSoftBasePaintColor(decodedBodyColor, assetRoutingBasePaint())
          : 0xc7cbd0;
      // 旧PR73で実GPU受入した原本材質Hash別の主色を通常表示へ復旧。
      // 入力色0の仕上げ（色を材質自体が持つ）はnullを返すため、車体の基本塗装の色を使う。
      const sourceFinishColor = sourceFinish ? sourceFinishTrialColor(sourceFinish, 'primary-only') : null;
      const bodyBaseColor = sourceFinishColor
        ?? (variantMode === 'reflection_only' ? 0x000000 : routedBodyColor);
      const baseColor = kind === 'glass' ? (glassMode === 'flat' ? 0x24303a : glassOpacityProfileForEnvironment(environmentMode).baseColor) : bodyBaseColor;
      const material = materialFactory(
        paintTexture,
        [mask0, mask1, mask2],
        baseColor,
        kind,
        allowedSides,
        projectionSides,
        projectionBounds,
        directUv,
        kind === 'glass',
        sourceFinish
      );
      if (sourceFinish) {
        material.userData.lo4fh6_source_mesh_finish_standard_auto = {
          original_binding_hash:sourceFinish.originalMaterialBindingHash,
          finish_code_raw:sourceFinish.finish_code_raw,
          required_input_colors:sourceFinish.required_input_colors,
          primary_color_rgba_hex:sourceFinish.primary_color_rgba_hex,
          secondary_color_rgba_hex:sourceFinish.secondary_color_rgba_hex,
          applied_source_color_slot:'primary',
          native_two_color_shader_applied:false,
          windows_visual_review_required:true,
        };
      }
      if (kind === 'body') applyWheelArchSuppressionProfileToMaterial(material, wheelArchProfile || wheelArchSuppressionProfileForMesh(null));
      if (stockKey) addStockLiveryToMaterial(material, stockLivery);
      // 未承認Facing候補を実行時切替にせず、受入済みの通常DoubleSideを維持。
      if (kind === 'glass') material.side = THREE.DoubleSide;
      if (kind === 'glass' && material?.userData) {
        material.userData.lo4GlassProjectionSides = projectionSides;
        material.userData.lo4WindowGlassOriginal = windowGlassOriginal;
        applyWindowTintToGlassMaterial(material);
      }
      materialCache.set(key, material);
      (kind === 'glass' ? variantGlassList : variantPaintList).push(material);
    }
    return materialCache.get(key);
  };

  // 原本の材質のまま描く部品の上に重ねる、ペイントのステッカーの層だけの材質（2026-11-27）。車体のペイントと同じ
  // 作り（覆い・投影・色の調整）で、色はステッカーの色、透明度はステッカーの覆う割合にし、覆わない所は捨てる。
  // 下地の色・ラメ等は混ぜない。資源の割り当て（PBR の材質）のときだけ作る。シェーダーは 1 つ足す（鍵は固定）。
  // 切り抜き（2026-12-09）：下の部品の材質が切り抜き（網の穴の開いた板等。alphaMap と alphaTest）なら、その画像と
  // 値を渡し、画像の値が値より小さい所（穴）を捨てる（下の材質と同じ穴。層の覆う割合は変えない）。値は uniform で渡す。
  const liveryOverlayMaterial = (allowedSides, projectionSides, baseMaterial = null) => {
    const cutoutMap = baseMaterial?.alphaMap || null;
    const cutoff = Number(baseMaterial?.alphaTest);
    const cutout = cutoutMap && cutoff > 0 && cutoff < 1;
    const key = `${variantMode}:livery-overlay:${allowedSides}:${projectionSides}`
      + (cutout ? `:cutout:${cutoutMap.uuid}:${cutoff}` : '');
    if (!materialCache.has(key)) {
      const material = bodyMaterialFactory(paintTexture, [mask0, mask1, mask2], 0x000000, 'body', allowedSides,
        projectionSides, projectionBounds, true, true, null);
      if (!String(material?.userData?.lo4MaterialMode || '').endsWith('-section-aware-v2')) {
        material?.dispose?.();
        materialCache.set(key, null);
        return null;
      }
      if (cutout) {
        material.alphaMap = cutoutMap;
        material.userData.lo4Uniforms.lo4OverlayCutoff = {value: cutoff};
        material.userData.lo4OverlayCutout = cutoff;
      }
      const previous = material.onBeforeCompile;
      material.onBeforeCompile = (shader, renderer) => {
        previous(shader, renderer);
        const decalMix = 'diffuseColor.rgb = mix(diffuseColor.rgb, lo4Decal.rgb, lo4Decal.a);';
        if (!shader.fragmentShader.includes(decalMix)) throw new Error('ステッカーの層の材質の文が見つかりません');
        shader.fragmentShader = shader.fragmentShader.replace(decalMix,
          `${decalMix}
      // 原本の材質の部品の上に重ねる層：ステッカーの色と覆う割合だけを出す（覆わない所は描かない）
      diffuseColor = vec4(lo4Decal.rgb, lo4Decal.a);
      if (diffuseColor.a < 0.004) discard;`);
        if (cutout) {
          const chunk = '#include <alphamap_fragment>';
          if (!shader.fragmentShader.includes(chunk)) throw new Error('切り抜きの層の材質の文が見つかりません');
          shader.uniforms.lo4OverlayCutoff = material.userData.lo4Uniforms.lo4OverlayCutoff;
          shader.fragmentShader = `uniform float lo4OverlayCutoff;
${shader.fragmentShader.replace(chunk,
            `// 下の材質の切り抜き（穴）を抜く。層の覆う割合は変えない
      if (texture2D(alphaMap, vAlphaMapUv).g < lo4OverlayCutoff) discard;`)}`;
        }
      };
      const previousKey = material.customProgramCacheKey;
      material.customProgramCacheKey = () => `${previousKey()}:livery-overlay${cutout ? ':cutout' : ''}`;
      // 下の部品と同じ面なので手前へずらす
      material.polygonOffset = true;
      material.polygonOffsetFactor = -1;
      material.polygonOffsetUnits = -4;
      material.userData.lo4fh6_livery_overlay = true;
      materialCache.set(key, material);
      variantPaintList.push(material);
    }
    return materialCache.get(key);
  };
  const liveryOverlayTargets = [];
  const lampLenses = [];

  let paintCount = 0;
  const sourceNeutralRoleCounts = {};
  viewerEvent('appearance-defaults', '', {sourceMaterial:sourceNeutralResearch, neutralLiveryGrade:sourceLiveryNeutralResearch, defaultOn:true, runtimeSwitches:false});
  if (sourceLiveryNeutralResearch) viewerEvent('source-livery-neutral-research', '', {originalGrade:liveryColorGradeForEnvironment('studio'),neutralizedColorGrade:true,lightsUnchanged:true,exposureUnchanged:true,xboxApproved:false});
  let glassCount = 0;
  let meshCount = 0;
  // 原本マテリアルの署名が存在するときだけFEOW経路を選ぶ。車種IDでは分岐しない。
  const sourceTireDxilAutoApply = shouldAutoApplySignedFeow(root, wheelSource);
  const sourceTireDxilAudit = sourceTireDxilAutoApply ? auditOriginalDxilTwoTextures(root) : null;
  // 通常GUIでは原本材質をOFFにしない。開発URLで明示OFFの場合は
  // FEOW原本画像の不一致と混同せず、未対応の組合せとして説明して停止する。
  if (sourceTireDxilAutoApply && !sourceNeutralResearch) {
    throw new Error('開発用の原本材質OFFは、確認済み原本FEOW側面文字との併用に対応していません。通常表示では原本材質ONで使用してください。');
  }
  if (sourceTireDxilAutoApply && !sourceTireDxilAudit?.ok) {
    const issues = Array.isArray(sourceTireDxilAudit?.issues) && sourceTireDxilAudit.issues.length
      ? sourceTireDxilAudit.issues : ['FEOW原本二画像の署名監査に失敗（詳細項目なし）'];
    throw new Error('原本FEOW-DXIL二画像の材質・出典不一致: ' + JSON.stringify(issues));
  }
  let sourceTireDxilApplied = 0;
  let sourceTireOriginalNormalRetained = 0;
  let sourceTireNormalAutoRetained = 0;
  let sourceTireCompoundAutoRetained = 0;
  // 側面文字あり（原本TextSwitch=1）の側面は、複合材質を掛けずNormalのみで残す（Python側で署名）。
  let sourceTireTextSidewallNormalOnly = 0;
  let sourceTireNeutralMaterialInstances = 0;
  const sourceTireNormalExpectedClaims = [];
  const sourceTireNormalWheelClaims = [];
  const sourceTireFeowWheelClaims = [];
  const wheelArchSuppressionProfiles = {};
  let sourceMirrorHousingCompared = 0;
  let sourceMirrorFactoryStandardApplied = 0;
  let sourceMirrorOriginalGlbRetained = 0;
  let sourceBodyTrimColorApplied = 0;
  const sourceBodyTrimMisses = [];
  const sourceBodyTrimApplied = [];
  const sourceMirrorOriginalGlbReasons = {};
  const sourceAccessoryReviewCounts = {};
  let sourceNonPaintTrimGuarded = 0;
  // 点いている灯の発光部の箱（色付きのレンズを光らせるかを決める。2026-11-23）
  const litLampBoxes = litLampBoxesFor(root);
  root.traverse(child => {
    if (!child.isMesh) return;
    meshCount += 1;
    const category = meshCategory(child);
    if (child.userData?.lo4fh6_mirror_housing_source_compare === true)
      sourceMirrorHousingCompared++;
    const accessoryClass = child.userData?.lo4fh6_source_accessory_compare;
    if (accessoryClass)
      sourceAccessoryReviewCounts[accessoryClass] = (sourceAccessoryReviewCounts[accessoryClass] || 0) + 1;
    if (child.userData?.lo4fh6_source_nonpaint_trim_guarded)
      sourceNonPaintTrimGuarded++;
    if (sourceNeutralResearch) {
      const evidence = sourceNeutralMaterialRole(child);
      const role = evidence.role || evidence.reason;
      sourceNeutralRoleCounts[role] = (sourceNeutralRoleCounts[role] || 0) + 1;
      if (evidence.role) child.userData.lo4fh6_research_source_material_role = evidence.role;
    }
    child.userData.lo4_base_visible = category !== 'hidden';
    child.visible = child.userData.lo4_base_visible && meshPartVisible(child);
    // 車種共通：署名済WheelStyleはpaint/glass等の名前分類よりも原本を優先。
    // GLB/GLTFLoader/UV署名が全一致したWheelだけを保持し、未署名への代替はしない。
    if (wheelSource === 'source-verified' && sourceNeutralResearch
        && retainVerifiedSourceWheelMap(child, wheelTextureDrawn)) {
      // MaterialBin/ShaderBinのBaseColorAlpha_Textureは真正Swatchだが、
      // car_automotive_paintのg_CarUserColor0合成後の完成色ではない。
      // 元GLTFLoader材質はそのまま維持し、誤った「色確認済み」を防ぐ。
      if (child.material?.userData?.lo4fh6_wheel_paint_output_color_unresolved === true) {
        wheelPaintOutputColorUnresolved++;
        // 署名済みGLBのModelBin/materialIdと外部g_CarUserColor0を結ぶ
        // 既存の厳密ルートだけ使う。ここでは色を適用せず入力証拠を計数する。
        const routed = wheelPaintColorForMesh(child);
        if (routed?.routeSource === 'material-id-evidence')
          wheelPaintOutputColorRouteProven++;
        else
          wheelPaintOutputColorRouteMissing++;
        // 原本map/UV/Shader署名を保持。出典済み自動ルート以外は通常表示しない。
        // リップ等（lip・rim3・detail・detail2）の組にペイントの記録が無く、原本 MatI の既定色になったときは、
        // 先に軸の第 1 のホイールの塗装（検証済みの補助の経路）を使う。参照製品と同じ順番。
        // 2026-11-18：Car 3128 のゲームのサムネイルで、記録の無いリップ（ビードロックのリング）は軸の
        // ホイールの色（黒）だった（原本 MatI の既定色は黄緑）。ホイールの記録が無いペイントは既定色のまま。
        const genericPrimaryRoute = (!routed || routed.colorOrigin === 'original-wheel-mati-default')
          ? wheelGenericPrimaryColorForMesh(child) : null;
        const previewRoute = genericPrimaryRoute || routed;
        const finishRecord = renderContract?.wheel_paint_colors?.groups?.[previewRoute?.group];
        // 原本MaterialBin/ShaderBin SHA・MatI外部色入力が一致するなら
        // NormalPaint ID1も通常接続。原本Swatchの緑RGBを完成塗装と誤認しない。
        const signedDecision = sourceWheelStandardAutoEligible(previewRoute, finishRecord);
        const signedStandard = sourceWheelStandardAutoEnabled && signedDecision.ok;
        let sourceWheelPaintApplied = false;
        let sourceWheelPaintRejectReason = signedDecision.reason;
        if (signedStandard) {
          const finishEvidence = wheelFinishDecision(finishRecord, {
            hasExactMeshRoute: sourceWheelFinishHasExactMeshRoute(previewRoute),
          });
          // 単一標準入口。研究用の強制実行分岐を介さず元署名で自動判定。
          const preview = sourceWheelPrimaryPaintStandard(child, previewRoute, {finishEvidence});
          if (preview.status === 'source-signed-applied') {
            if (installWheelFlop(preview.material, wheelRecordFlopLayer(previewRoute?.group))) wheelFlopApplied++;
            child.material = trackMaterial(preview.material);
            child.userData.lo4fh6_wheel_paint_primary_standard = true;
            child.userData.lo4fh6_wheel_paint_finish_research = preview.finishName;
            sourceWheelPaintApplied = true;
            if (previewRoute?.fallbackEvidence)
              child.userData.lo4fh6_wheel_paint_fls_fallback_research = previewRoute.fallbackEvidence;
            wheelPaintColorResearchApplied++;
            // 標準署名ルートの実GPU提出もUUIDで照合する。
            wheelResearchAppliedUuids.add(child.uuid);
            if (previewRoute?.routeSource === 'source-signed-generic-primary' && previewRoute?.token === 'lip')
              wheelLipResearchUuids.add(child.uuid);
          } else {
            sourceWheelPaintRejectReason = preview.reason;
            wheelPaintColorResearchRejected[preview.reason] =
              (wheelPaintColorResearchRejected[preview.reason] || 0) + 1;
          }
        }
        if (child.visible && !sourceWheelPaintApplied) {
          // 不明なWheelPaintを緑Swatchや推測RGBで描画PASSにしない。
          // 各原本ModelBin+MatIの署名不一致位置を一度のWindows GPUログで特定する。
          const failureReason = String(sourceWheelPaintRejectReason
            || 'wheel-original-material-signature-unavailable');
          const meshSource = String(wheelMetadataForMesh(child, 'lo4_source_entry') || '');
          const materialId = wheelMetadataForMesh(child, 'lo4_wheel_material_id');
          const materialName = String(wheelMetadataForMesh(child, 'lo4_wheel_material_name') || '');
          const sourceKey = normalizedSourceEntry(meshSource);
          const exactSourceRows = wheelPaintEvidenceRows().filter(
            row => normalizedSourceEntry(String(row?.source_entry || '')) === sourceKey
          );
          const materialRows = exactSourceRows.filter(row => (
            materialId !== null && materialId !== undefined && materialId !== ''
            && Number(row?.material_id) === Number(materialId)
          ));
          const sourceRouteEvidence = {
            sourceEntry: meshSource,
            materialId: materialId ?? null,
            materialName,
            exactSourceRows: exactSourceRows.length,
            sourceMaterialIdRows: materialRows.length,
            candidateGroup: previewRoute?.group ?? null,
            originalGreenSwatchSourceInput:
              child.material?.userData?.lo4fh6_wheel_paint_original_green_source_input === true,
            reason: failureReason,
            xboxApproved: false,
          };
          viewerEvent('wheel-paint-route-unsigned-source-evidence',
            failureReason, sourceRouteEvidence);
          throw new Error('原本WheelPaintの完成色を解決できません: ' + failureReason
            + ' [原本材質ID=' + String(sourceRouteEvidence.materialId)
            + ',原本Source一致=' + exactSourceRows.length
            + ',Source+MatI一致=' + materialRows.length + ']');
        }
      }
      // 外部の色の入力を持たない標準の材質（car_standard）のホイールの部品（rim 等）も、ペイントの
      // ホイールの記録が有効なら、その色と仕上げで描く（standardWheelPaintMaterial）。記録が無ければ原本のまま。
      const standardPaint = child.material?.userData?.lo4fh6_wheel_paint_output_color_unresolved === true
        ? null : standardWheelPaintMaterial(child);
      if (standardPaint) {
        if (installWheelFlop(standardPaint.material, wheelRecordFlopLayer(standardPaint.group))) wheelFlopApplied++;
        child.material = trackMaterial(standardPaint.material);
        child.userData.lo4fh6_wheel_standard_material_paint = standardPaint.group;
        child.userData.lo4_wheel_paint_color = standardPaint.colorHex;
        wheelStandardMaterialPainted++;
      }
      wheelTextureRetained++;
      return;
    }
    if (category === 'paint') {
      const directUv = Boolean(child.geometry.getAttribute('uv3'));
      const wheelArchProfile = wheelArchSuppressionProfileForMesh(child);
      const sourceFinish = variantMode === 'asset_routing' && sourceMeshFinishVerifiedGroups
        ? partOptionSafeFinish(child, () => sourceMeshFinishForPaintMesh(child.userData, sourceMeshFinishVerifiedGroups))
        : null;
      // 塗装に上げたカーボン等の部品は、結び付いた塗る場所の記録の仕上げで描く（車体の地の色で塗らない）。
      const groupFinish = sourceFinish
        || (variantMode === 'asset_routing' ? recoveredPaintGroupFinish(child) : null);
      // メーカー指定色の項目の材質が色でない塗る場所（2026-12-07。Stripes の livery_sticker・nodraw 等）：原本の
      // livery_sticker（シェーダー car_livery、画像の割当なし）はペイントのステッカーだけを載せ、nodraw（car_nodraw）は
      // 描かない。以前は先頭の項目（車体）の色で塗っていた。ステッカーの層を作れない（UV が無い等）ときは描かない。
      const slotKind = groupFinish?.manufacturer_slot_material_kind;
      const slotOverlay = slotKind === 'livery' && directUv
        ? liveryOverlayMaterial(meshAllowedSides(child, category), meshProjectionSides(child)) : null;
      if (slotKind === 'livery' || slotKind === 'nodraw') {
        if (slotOverlay) {
          child.material = slotOverlay;
          child.castShadow = false;
        } else {
          child.visible = false;
        }
        child.userData.manufacturerSlotMaterialKind = slotKind;
      } else {
      child.material = liveryMaterial(
        'body',
        meshAllowedSides(child, category),
        meshProjectionSides(child),
        directUv,
        wheelArchProfile,
        groupFinish,
        null,
        stockLiveryTextureForMesh(child)
      );
      }
      child.userData.lo4_wheel_arch_suppression_profile = wheelArchProfile.key;
      wheelArchSuppressionProfiles[wheelArchProfile.key] = (wheelArchSuppressionProfiles[wheelArchProfile.key] || 0) + 1;
      paintCount += 1;
    } else if (category === 'glass') {
      const directUv = Boolean(child.geometry.getAttribute('uv3'));
      child.material = liveryMaterial(
        'glass',
        meshAllowedSides(child, category),
        meshProjectionSides(child),
        directUv,
        null,
        null,
        windowGlassOriginalForMesh(child)
      );
      child.renderOrder = 2;
      glassCount += 1;
      // 窓として描く trim の部品で、模様の UV が車体の範囲にある物には、車体の面の模様の層を重ねる（2026-12-08）
      if (windowTrimDrawsBodyLivery(child)) liveryOverlayTargets.push(child);
    } else if (category === 'hidden') {
      child.visible = false;
    } else if (child.userData?.lo4fh6_factory_livery_sticker_shown) {
      // 純正の模様の板：模様の画像（色と透明度）を車体の上に重ねる。板は車体とほぼ同じ面なので、手前へずらして描き、
      // 影は落とさない。艶は塗装に合わせる（原本の材質は Roughness_Shift で艶を上げている）。
      const record = factoryLiveryStickerRecord(child);
      const plateColor = factoryLiveryStickerColorHex(record);
      const plateSurface = factoryLiveryPlateSurface(record);
      if (plateColor && !record?.texture?.file) {
        // 一色に塗る板（2026-12-22。4147 の三色の帯）：画像の板と同じく、深さを書かず描く順で重ね、手前へずらす
        const key = `factory-livery-color:${plateColor}:${plateSurface.key}`;
        if (!neutralMaterials.has(key)) {
          neutralMaterials.set(key, trackMaterial(new THREE.MeshPhysicalMaterial({
            color: Number.parseInt(plateColor.slice(1, 7), 16),
            transparent: true,
            depthWrite: false,
            ...plateSurface.options,
            polygonOffset: true,
            polygonOffsetFactor: -2,
            polygonOffsetUnits: -2,
          })));
        }
        child.material = neutralMaterials.get(key);
        stockPlateDrawOrder(child);
        child.castShadow = false;
        return;
      }
      // 板が結び付く塗る場所の項目の材質が、純正の模様の層（car_automotive_paint の BaseLivery）の板（2026-12-23）。
      // ゲームは塗る場所の項目の材質で板を描く（2992 の丸・4147 の NoDraw と同じ決まり）ので、板の材質（car_livery）
      // でなく層の材質で描く：層の画像（切り抜く層は Alpha_Texture の R を A に掛けた物）を 0.5 で切り抜き、上塗りを付ける
      // （ClearCoatOnLiveryBool が真。4090 Lancer の翼の板 UniqueLivery_template は Stripes2 の carpaint_livery）。
      const layerPlate = plateLayerLook(child, record);
      const texture = layerPlate?.texture || (record?.texture?.file ? sourceBodyTrimTextures.get(record.texture.file) : null);
      if (!texture) {
        child.visible = false;
        return;
      }
      const channel = layerPlate ? 0 : (Number(record.texture.uv_channel) === 1 ? 1 : 0);
      const file = layerPlate ? layerPlate.file : record.texture.file;
      const solid = !layerPlate && isSolidLiveryPlate(child, record);
      const key = `factory-livery:${file}:${channel}:${layerPlate ? layerPlate.key : plateSurface.key}${solid ? ':solid' : ''}`;
      if (!neutralMaterials.has(key)) {
        neutralMaterials.set(key, trackMaterial(new THREE.MeshPhysicalMaterial({
          color: 0xffffff,
          map: sourceBodyTrimTextureView({hex: key, texture, channel, repeat: layerPlate ? [1, 1] : record.texture.repeat}),
          transparent: !solid,
          // 板どうしは深さを比べず、描く順で重ねる（stockPlateDrawOrder）。深さを書くと、同じ面の三角形どうしが
          // 角度によって入れ替わり、ちらつく（4145 の「12」と帯。2026-12-15）。
          depthWrite: solid,
          alphaTest: layerPlate?.cutout ? 0.5 : solid ? 0 : 0.02,
          ...(layerPlate ? layerPlate.options : plateSurface.options),
          polygonOffset: true,
          polygonOffsetFactor: -2,
          polygonOffsetUnits: -2,
        })));
      }
      child.material = neutralMaterials.get(key);
      if (layerPlate) child.userData.lo4PlateLayerFile = layerPlate.file;
      if (solid) {
        child.userData.lo4PlateSolid = true;
        child.castShadow = true;
        return;
      }
      stockPlateDrawOrder(child);
      child.castShadow = false;
    } else {
      // 実ゲームのCB4/CB11実値がないため、明示研究起動時の模擬値でのみ
      // FEOW原本PS/VSO文字式をsidewall4メッシュに適用。車体・原本Wheel20・Treadは不変。
      // 文字MatIは役割名（sidewall/whitewall等）でなくPython側の原本文字署名で判定する。
      if (sourceTireDxilAutoApply && child.userData?.lo4_part_type === 'Tire'
          && child.material?.userData?.lo4fh6_original_feow_two_textures === true) {
        const e = child.material?.userData || {};
        child.material = trackMaterial(createDxilVsPsResearchMaterial(THREE, child, {
          sourceVerifiedAutomatic:true,
          shaderPsoSha:e.feow_dxil_shader_pso_sha256,
          shaderVsoSha:e.feow_dxil_shader_vso_sha256,
          texture30SwatchSha:e.feow_dxil_t30_swatch_sha256,
          texture29SwatchSha:e.feow_dxil_t29_swatch_sha256,
          // 原本MatI→親MaterialBin→ShaderBin DFPRで解決した値（FEOWは0.25,1.2/-0.28）。
          tiling:e.lo4fh6_source_text_uv_tiling,slide:e.lo4fh6_source_text_slide,
          // 止まっている車の表示なので、くっきりした文字（TextTexture0）だけを使う（ぼかした文字は走行中の版）。
          runtimeSource:'synthetic-research-not-xbox',wheelParam:16,wheelBlend:0,
          xboxApproved:false,productDefaultChanged:true,
        }));
        child.userData.lo4fh6_feow_signed_auto_applied = true;
        sourceTireFeowWheelClaims.push({
          wheel:child.userData.lo4_tire_source_wheel,
          sourceModelbinSha256:child.userData.lo4_tire_original_modelbin_sha256,
          materialId:child.userData.lo4_tire_original_material_id,
        });
        sourceTireDxilApplied++;
        return;
      }
      // 原本MatI/ShaderBin/BC5+MeshBlob UVが揃ったTire Normal研究材質のみ、
      // GLTFLoaderで正常に生成されたnormalMapを維持。原本FEOWの4輪処理より後順位。
      // 署名済み研究GLB以外の通常タイヤ・Wheel・車体材質には一切影響しない。
      if (child.userData?.lo4_part_type === 'Tire'
          && child.material?.userData?.lo4fh6_original_tire_normal_research === true) {
        const proof = child.material.userData;
        if (wheelSource !== 'source-verified' || !sourceNeutralResearch
            || proof.shader_equivalent !== false || proof.xbox_approved !== false
            || !/^[0-9a-f]{64}$/.test(String(proof.source_swatch_sha256 || ''))
            || !child.material.normalMap || !child.geometry?.getAttribute('uv')) {
          throw new Error('原本Tire Normal研究材質のGLTFLoader/MatI/Shader署名が不一致');
        }
        sourceTireOriginalNormalRetained++;
        sourceTireNormalExpectedClaims.push(proof.lo4fh6_source_original_tire_normal_expected_mesh_count);
        // 新GLBでは元ModelBin LOD0の輪別Material-ID/役割数もGPU保持時に監査する。
        // 旧Windows受入済みGLBに本署名が無い場合は従来の12/16互換を維持。
        if (proof.lo4fh6_source_original_tire_normal_expected_wheel_role_count !== undefined) {
          sourceTireNormalWheelClaims.push({
            wheel: child.userData?.lo4_tire_source_wheel
              ?? child.geometry?.userData?.lo4_tire_source_wheel,
            sourceModelbinSha256: proof.source_modelbin_sha256,
            materialId: proof.source_original_mati_id,
            expectedWheelRoleCount: proof.lo4fh6_source_original_tire_normal_expected_wheel_role_count,
          });
        }
        if (proof.lo4fh6_source_signed_normal_auto === true) sourceTireNormalAutoRetained++;
        // NormalとExtra/BlurがGLTFLoader最終材質で両方保持された輪のみ計数。
        if (proof.lo4fh6_tire_source_rgba_compound_research === true
            && renderContract?.lo4fh6_source_tire_standard_required === 'original-normal-compound-source-signed-v1') {
          if (proof.lo4fh6_source_signed_normal_auto !== true
              || !child.material.aoMap || !child.material.roughnessMap
              || !['source_extra_swatch_sha256',
                   'source_blur_extra_swatch_sha256',
                   'source_blur_normal_swatch_sha256'].every(key =>
                      /^[0-9a-f]{64}$/.test(String(proof[key] || '')))) {
            throw new Error('統合Tireの原本Normal/Extra/BlurがGLTFLoaderで保持されていません');
          }
          sourceTireCompoundAutoRetained++;
        } else if (proof.source_text_sidewall_compound_skipped === true
            && proof.original_text_switch === 1
            && proof.lo4fh6_source_signed_normal_auto === true
            && renderContract?.lo4fh6_source_tire_standard_required === 'original-normal-compound-source-signed-v1') {
          // 原本TextSwitch=1の側面は文字を潰さないよう複合を掛けない。Normalのみ保持を確認して数える。
          sourceTireTextSidewallNormalOnly++;
        }
        child.userData.lo4fh6_tire_original_normal_research_retained = true;
        if (installTireRelief(child.material) || child.material.userData?.lo4TireReliefInstalled === true) tireReliefApplied++;
        installTireLines(child.material);
        return;
      }
      // 署名済WheelはRole判定より先に保持済み。ここでは未証明材質のみ扱う。
      // 未署名Tireが初期仮材質→中立表示材質へ変更されても、
      // 原本Shader非適用という事実をGPU検査まで保持する。
      // 原本Normal/FEOWの署名済み経路は上のreturnで保護済み。
      if (child.userData?.lo4_part_type === 'Tire'
          || child.geometry?.userData?.lo4_part_type === 'Tire') {
        const originalName = String(child.material?.name || '');
        if (originalName === 'Local-source-tire-research-neutral'
            || originalName.startsWith('PRIVATE-diagnostic-original-tire-not-game-shader')) {
          child.userData.lo4fh6_original_tire_diagnostic_material_retained = true;
          sourceTireNeutralMaterialInstances++;
        }
      }
      const profile = neutralSurfaceProfile(child, category);
      if (profile === 'source_mirror_original_glb') {
        // 元GLTFLoaderの原本材質だけを保持。C_liveryの車体ピンクや
        // 未証明の工場白RGBを推測適用しない。材質実体が欠ければ明示エラー。
        const originals = Array.isArray(child.material) ? child.material : [child.material];
        if (!originals.length || originals.some(mat => !mat?.isMaterial))
          throw new Error('原本Mirror工場色候補がなく、保持するGLB材質もありません');
        const unavailable = child.userData.lo4fh6_mirror_factory_preview_unavailable;
        sourceMirrorOriginalGlbReasons[unavailable] = (sourceMirrorOriginalGlbReasons[unavailable] || 0) + 1;
        child.userData.lo4fh6_mirror_original_glb_material_retained = true;
        sourceMirrorOriginalGlbRetained++;
        return;
      }
      if (child.userData?.lo4fh6_signed_mirror_factory_color)
        sourceMirrorFactoryStandardApplied++;
      const wheelPaint = wheelPaintMaterialOptions(child, profile);
      // 原本の材質インスタンスはモデルファイルごとにmaterialIdが別空間。
      // 他製品と同じく部品(出典ModelBin)+材質スロットを一組で扱う。
      // 未承認研究ONのみに適用し、通常版のマテリアルcacheは完全不変。
      const originalMaterialProof = sourceNeutralResearch ? sourceNeutralMaterialRole(child) : null;
      const materialInstanceKey = originalMaterialProof?.role
        ? `:source:${normalizedSourceEntry(child.userData?.lo4_source_entry || child.userData?.source_archive_member || child.geometry?.userData?.lo4_source_entry || child.name)}:${originalMaterialProof.materialId ?? 'name-only'}:${originalMaterialProof.material}`
        : '';
      const bodyTrim = wheelPaint ? null : sourceBodyTrimColor(child, profile, litLampBoxes);
      if (!wheelPaint && !bodyTrim && sourceBodyTrimMisses.length < 40) {
        // 原本の色を使わなかった部品の記録（診断用。中立色のまま描く）。
        sourceBodyTrimMisses.push({
          mesh: String(child.userData?.lo4_source_mesh_name || child.name || '').slice(0, 80),
          profile, category,
          sha: String(child.userData?.lo4fh6_original_material_sha256 || '').slice(0, 12),
        });
      }
      const bucketPass = wheelPaint ? null : sourceBucketAlphaPass(child, bodyTrim);
      const materialKey = wheelPaint
        ? `${profile}:wheel:${wheelPaint.routed.group}:${wheelPaint.routed.colorHex}:${wheelPaint.materialKeySuffix}${materialInstanceKey}`
        : `${profile}${materialInstanceKey}${bodyTrim ? ':bodytrim:' + bodyTrim.hex : ''}${bucketPass ? ':' + bucketPass.key : ''}`;
      if (!neutralMaterials.has(materialKey)) {
        const material = new THREE.MeshPhysicalMaterial(
          wheelPaint?.options
            || (bodyTrim?.lens ? lampLensMaterialOptions(bodyTrim.lens)
              // ランプの枠・反射板・発光部は不透明（点いている灯は発光を足す）。
              : bodyTrim ? {...neutralSurfaceMaterialOptions(bodyTrim.baseProfile
                || (SOURCE_LAMP_PROFILES.has(profile) ? 'trim' : profile)),
                color: bodyTrim.color,
                ...partRmaoMaterialOptions(bodyTrim.rmao),
                ...(bodyTrim.texture ? {map: sourceBodyTrimTextureView(bodyTrim)} : {}),
                ...(bodyTrim.opacity ? {transparent: true, opacity: bodyTrim.opacity, depthWrite: false} : {}),
                ...(bodyTrim.alphaTexture ? {transparent: true, depthWrite: false, alphaTest: 0.02} : {}),
                ...(bodyTrim.normal ? {normalMap: lampTextureView(bodyTrim.normal),
                  normalScale: new THREE.Vector2(bodyTrim.normal.intensity, bodyTrim.normal.intensity)} : {}),
                ...(bodyTrim.emission ? {emissive: bodyTrim.emission.hex,
                  emissiveIntensity: bodyTrim.emission.intensity,
                  ...(bodyTrim.emission.map ? {emissiveMap: lampTextureView(bodyTrim.emission.map)} : {})} : {}),
                ...(bodyTrim.surfaceOverrides || {}), ...(bucketPass?.options || {})}
                : neutralSurfaceMaterialOptions(profile)));
        if (bodyTrim?.lens) installLampLensFilter(material, bodyTrim.lens);
        // 点いている灯の発光（レンズは重なる灯の光り）は「ライト」で入・切する
        if (bodyTrim && !wheelPaint) {
          registerLampLight(material, bodyTrim.lens ? (bodyTrim.lens.glow || bodyTrim.lens.emission) : bodyTrim.emission);
        }
        if (bodyTrim?.carbon) installCarbonWeave(material, bodyTrim.carbon);
        if (bodyTrim?.alphaMask) installBodyTrimAlphaMask(material, bodyTrim.alphaMask);
        if (bodyTrim?.rmao) installPartRmao(material, bodyTrim.rmao);
        if (wheelPaint && installWheelFlop(material, wheelRecordFlopLayer(wheelPaint.routed.group))) wheelFlopApplied++;
        neutralMaterials.set(materialKey, trackMaterial(material));
      }
      child.material = neutralMaterials.get(materialKey);
      if (bodyTrim?.lens) child.renderOrder = bodyTrim.lens.inner ? LAMP_INNER_LENS_RENDER_ORDER : 0;
      if (bodyTrim?.lens) lampLenses.push(child);
      if (!wheelPaint && maskedLiveryOverlayMesh(child)) liveryOverlayTargets.push(child);
      if (bodyTrim) {
        child.userData.lo4fh6_body_trim_original_color = bodyTrim.hex;
        // 画像は後から読まれて付くことがあるので、画像の有無に関わらず形の UV を先にずらしておく
        applyLicensePlateCharacters(child);
        sourceBodyTrimColorApplied++;
        if (sourceBodyTrimApplied.length < 40)
          sourceBodyTrimApplied.push({
            mesh: String(child.userData?.lo4_source_mesh_name || child.name || '').slice(0, 80),
            profile, color: bodyTrim.hex,
          });
      }
      if (wheelPaint) {
        child.userData.lo4_wheel_paint_applied = true;
        child.userData.lo4_wheel_paint_group = wheelPaint.routed.group;
        child.userData.lo4_wheel_paint_color = wheelPaint.routed.colorHex;
        child.userData.lo4_wheel_paint_finish_code = wheelPaint.routed.finishCode;
        child.userData.lo4_wheel_paint_route_source = wheelPaint.routed.routeSource || '';
        child.userData.lo4_wheel_paint_finish_material = wheelPaint.routed.finishMaterial?.materialName || '';
        child.userData.lo4_wheel_paint_finish_roughness = wheelPaint.routed.finishMaterial?.roughness ?? null;
        child.userData.lo4_wheel_paint_finish_metalness = wheelPaint.routed.finishMaterial?.metalness ?? null;
        child.userData.lo4_wheel_paint_finish_clearcoat = wheelPaint.routed.finishMaterial?.clearcoat ?? null;
        child.userData.lo4_wheel_paint_finish_clearcoat_roughness = wheelPaint.routed.finishMaterial?.clearcoatRoughness ?? null;
        child.userData.lo4_wheel_paint_finish_env_map_intensity = wheelPaint.routed.finishMaterial?.envMapIntensity ?? null;
      }
    }
  });
  stockPlateLayerOrder(root);
  lampLensLayerOrder(root, lampLenses);
  // 原本の材質のまま描いた部品（カーボン等）の上に、ペイントのステッカーの層を重ねる（2026-11-27）。部品の子にし、
  // 形（geometry）は共有する。表示・非表示は親に従う（子の印は持たせない）。影は落とさない。
  let liveryOverlayCount = 0;
  for (const target of liveryOverlayTargets) {
    const material = liveryOverlayMaterial(meshAllowedSides(target, 'paint'), meshProjectionSides(target),
      target.material);
    if (!material) continue;
    const overlay = new THREE.Mesh(target.geometry, material);
    overlay.name = `${target.name || 'part'} livery overlay`;
    overlay.userData = {lo4fh6_livery_overlay: true};
    overlay.castShadow = false;
    overlay.receiveShadow = target.receiveShadow;
    // 窓として描く部品（windowTrimDrawsBodyLivery）の模様の層は、窓（renderOrder 2・半透明）の後に描く（2026-12-09）。
    // 前に描くと、窓の暗い面（不透明度 0.88〜0.96）が模様の上に重なり、1397 Agera のエンジンの覆いの窓で、車体と同じ
    // クリーム色の模様が暗い板に見えていた。原本の窓のシェーダー（car_window）は、模様の色を窓の面の色に混ぜ、
    // 模様の覆う割合で不透明にする（模様は窓の面そのもの）。ゲームの画像でも覆いの窓は車体と同じ色に見える。
    overlay.renderOrder = target.userData?.lo4WindowGlassTrim === 'glass' ? WINDOW_TRIM_LIVERY_RENDER_ORDER : 1;
    overlay.frustumCulled = target.frustumCulled;
    target.add(overlay);
    target.userData.lo4fh6_livery_overlay_added = true;
    liveryOverlayCount += 1;
  }
  window.__lo4fh6WindowGlassProbe = () => windowGlassProbe(root);
  // 標準原本Normalを採用した車両では、同じ最終シーン内のTireを
  // 過去の診断用ラバーへ部分的に戻して「表示成功」としない。
  // FEOWだけの旧受入経路、未対応Tire単体の診断表示はここでは変更しない。
  // Pythonが通常入口で原本Normalを構築したと宣言したのに、
  // GLTFLoader/Viewer側で旧材質を描画してしまう完全後退も成功扱いしない。
  const feowNormalContract = renderContract?.lo4fh6_source_tire_standard_required
    === 'original-feow-sidewall-plus-normal-source-signed-v1';
  // 側面文字は4輪×文字MatI数（FEOWは4、OW_b_Horizon等は8）。
  if (feowNormalContract && (sourceTireDxilApplied < 4 || sourceTireDxilApplied % 4 !== 0
      || sourceTireNormalAutoRetained === 0)) {
    throw new Error('FEOW側面4輪と原本Tire Normalが揃いません。旧ラバー材質への後退を拒否');
  }
  if (sourceTireDxilApplied > 0 && sourceTireNormalAutoRetained > 0 && !feowNormalContract) {
    throw new Error('FEOW側面文字とTire Normalの未署名混在を拒否');
  }
  if ((renderContract?.lo4fh6_source_tire_standard_required === 'original-normal-source-signed-v1'
       || renderContract?.lo4fh6_source_tire_standard_required === 'original-normal-compound-source-signed-v1'
       || feowNormalContract)
      && (wheelSource !== 'source-verified' || sourceTireNormalAutoRetained === 0)) {
    throw new Error('原本Tire Normalの標準生成結果がViewerに接続されていません。'
      + '旧GLB・旧材質への後退を拒否');
  }
  if (wheelSource === 'source-verified' && sourceTireNormalAutoRetained > 0
      && sourceTireNeutralMaterialInstances > 0) {
    throw new Error('署名済み原本Tire Normalと旧診断用ラバー材質が混在。'
      + '旧材質への無告知後退を拒否: 原本Normal=' + sourceTireNormalAutoRetained
      + ' 診断Tire=' + sourceTireNeutralMaterialInstances);
  }
  if (sourceTireNeutralMaterialInstances > 0 && wheelSource === 'source-verified') {
    const materialWarning = {
      diagnosticTireMeshCount: sourceTireNeutralMaterialInstances,
      originalModelBinGeometryMayBePresent: true,
      originalTireShaderMaterialNotVerified: true,
      xboxAppearanceApproved: false,
    };
    viewerEvent('source-tire-neutral-material-unverified', '', materialWarning);
    appendDistinctAssemblyDiagnosticLine(
      t('info.tire_neutral_unverified', {count: sourceTireNeutralMaterialInstances}));
  }
  if (sourceTireDxilAutoApply) {
    if (sourceTireDxilApplied !== sourceTireDxilAudit.sidewalls || sourceTireDxilApplied < 4)
      throw new Error('FEOW原本二画像側面材質4輪の保持数不一致');
    lo4fh6BuildId.sidewallMaterialsApplied = sourceTireDxilApplied;
    lo4fh6ModeLabelSidewall = {applied: sourceTireDxilApplied, total: sourceTireDxilAudit.sidewalls};
    updateModeLabel();
    window.__lo4fh6FeowDxilResearch = {...sourceTireDxilAudit,
      applied:sourceTireDxilApplied,carParams:'APPROXIMATED_SOURCE_DERIVED',
      wheelParam:16,blend:0.5,sourceTexturesVerified:true,
      productDefaultChanged:true,xboxApproved:false};
    viewerEvent('tire-feow-dxil-standard','',window.__lo4fh6FeowDxilResearch);
    assemblyInfo.textContent += '\n' + t('info.tire_sidewall_standard');
  }
  if (sourceTireOriginalNormalRetained > 0) {
    // 原本の車輪がちょうど 4 つの角でない車（3 輪・6 輪）は、変換の段階が WheelStyle に印（偽）を付ける。
    let sourceWheelNonStandardRoles = false;
    root.traverse(child => {
      const flag = child.userData?.lo4fh6_feow_standard_four_corner_eligible
        ?? child.userData?.lo4_feow_standard_four_corner_eligible;
      if (flag === false) sourceWheelNonStandardRoles = true;
    });
    const normalGate = sourceTireNormalCountGate({
      retained:sourceTireOriginalNormalRetained,
      autoRetained:sourceTireNormalAutoRetained,
      dxilApplied:sourceTireDxilApplied,
      claims:sourceTireNormalExpectedClaims,
      wheelClaims:sourceTireNormalWheelClaims,
      feowWheelClaims:sourceTireFeowWheelClaims,
      nonStandardWheelRoles:sourceWheelNonStandardRoles,
    });
    if (renderContract?.lo4fh6_source_tire_standard_required === 'original-normal-compound-source-signed-v1'
        && sourceTireCompoundAutoRetained + sourceTireTextSidewallNormalOnly !== normalGate.expected) {
      throw new Error('原本Tire複合材質のLOD0材質が不足または旧材質へ後退: 原本='
        + normalGate.expected + ' 実保持=' + sourceTireCompoundAutoRetained
        + ' 文字側面Normalのみ=' + sourceTireTextSidewallNormalOnly);
    }
    const normalStandard = normalGate.standard;
    const normalReport = {schema:'lo4fh6.tire.source-normal-pbr-research.v1',
      retained:sourceTireOriginalNormalRetained, expected:normalGate.expected, sourcedImagesOnly:true,
      sourceSignedAutoNormalRetained:sourceTireNormalAutoRetained,
      sourceSignedCompoundRGBA:sourceTireCompoundAutoRetained,
      sourceTextSidewallNormalOnly:sourceTireTextSidewallNormalOnly,
      compoundPbrShaderEquivalent:false,
      sourceUV:'MeshBlob-UV0-affine-research', shaderEquivalent:false,
      xboxApproved:false, productDefaultChanged:normalStandard};
    window.__lo4fh6TireOriginalNormalResearch = normalReport;
    viewerEvent(normalStandard ? 'source-tire-original-normal-standard'
      : 'source-tire-original-normal-research', variantMode || '', normalReport);
    appendDistinctAssemblyDiagnosticLine(
      t('info.tire_normal', {
        route: t(normalStandard ? 'info.tire_normal_standard' : 'info.tire_normal_research'),
        expected: normalGate.expected, retained: sourceTireOriginalNormalRetained}));
  }
  if (renderContract?.body_trim_colors) {
    const counts = renderContract.body_trim_colors.counts || {};
    const report = {
      schema:'lo4fh6.body-trim-original-color.applied.v1',
      appliedMeshCount:sourceBodyTrimColorApplied,
      sourceMaterials:counts.materials ?? null, resolvedMaterials:counts.resolved ?? null,
      unresolved:counts.unresolved || {}, gameShaderExact:false, xboxApproved:false,
      appliedSample:sourceBodyTrimApplied, neutralSample:sourceBodyTrimMisses,
      texturesLoaded:sourceBodyTrimTextures.size, textureFailures:sourceBodyTrimTextureFailures,
    };
    window.__lo4fh6SourceBodyTrimColor = report;
    viewerEvent('source-body-trim-original-color', variantMode || '', report);
    appendDistinctAssemblyDiagnosticLine(
      t('info.body_trim_colors', {
        applied: sourceBodyTrimColorApplied, resolved: counts.resolved ?? '?', materials: counts.materials ?? '?'}));
  }
  if (sourceMirrorOriginalGlbRetained > 0) {
    const report = {
      schema:'lo4fh6.source-mirror-factory.original-glb-retained.v1',
      retainedMeshCount:sourceMirrorOriginalGlbRetained,
      paletteUnavailableReasons:{...sourceMirrorOriginalGlbReasons},
      originalGlbMaterialUnchanged:true,
      factoryPreviewApplied:false,gameShaderExact:false,xboxApproved:false,
    };
    window.__lo4fh6SourceMirrorOriginalGlbRetained = report;
    viewerEvent('source-mirror-original-glb-retained', variantMode || '', report);
    appendDistinctAssemblyDiagnosticLine(
      t('info.mirror_glb_retained', {count: sourceMirrorOriginalGlbRetained}));
  }
  if (sourceMirrorFactoryStandardApplied > 0) {
    const report = {
      schema:'lo4fh6.source-mirror-factory.standard-route.v1',
      original:'ModelBin+MatI+UV3+ManufacturerColors Mirror slot0',
      appliedMeshCount:sourceMirrorFactoryStandardApplied,
      gameShaderExact:false,saveStateSelectorProven:false,
      windowsMirrorVisualPreviouslyAccepted:true,
    };
    window.__lo4fh6SourceMirrorFactoryStandard = report;
    viewerEvent('source-mirror-factory-standard', variantMode || '', report);
    appendDistinctAssemblyDiagnosticLine(
      t('info.mirror_factory_standard', {count: sourceMirrorFactoryStandardApplied}));
  }
  // 表示に影響しない元MatI照合件数のみ標準診断として記録する。
  if (sourceAccessoryStandardAutoEnabled) {
    const mirrorReport = {
      schema:'lo4fh6.mirror_housing.source_diagnostic.v1',
      modelBinMatIValidatedCount:sourceMirrorHousingCompared,
      previewCategory:'trim',previewMaterialProfile:'source_body_color',
      sourceOnly:true,shaderParityApproved:false,xboxApproved:false,
      productDefaultChanged:false,
    };
    window.__lo4fh6MirrorHousingSourceCompare = mirrorReport;
    viewerEvent('source-mirror-housing-compare', variantMode || '', mirrorReport);
    appendDistinctAssemblyDiagnosticLine(
      t('info.mirror_housing_compare', {count: sourceMirrorHousingCompared}));
  }
  if (sourceNeutralResearch) {
    window.__rm054SourceNeutralMaterialResearch = {
      roles: sourceNeutralRoleCounts, defaultChanged: false, xboxApproved: false,
      realMaterialNamesRequired: true, sourceSpecificColors: false,
    };
    viewerEvent('source-neutral-material-research', '', window.__rm054SourceNeutralMaterialResearch);
  }
  if (wheelSource === 'source-verified' && sourceNeutralResearch) {
    // GLTFLoaderで読めた原本画像を失わせた場合は灰色で成功扱いしない。
    if (sourceWheelMaterialAudit.glb !== wheelTextureRetained) {
      throw new Error(`原本Wheelテクスチャがシーン生成中に消失: GLB=${sourceWheelMaterialAudit.glb} 保持=${wheelTextureRetained}`);
    }
    sourceWheelMaterialAudit.variants.set(variantMode, {
      retained:wheelTextureRetained, drawn:wheelTextureDrawn, reported:false,
      unresolvedPaintOutputColor:wheelPaintOutputColorUnresolved,
      provenPaintInputRoutes:wheelPaintOutputColorRouteProven,
      unresolvedPaintInputRoutes:wheelPaintOutputColorRouteMissing,
      standardMaterialPainted:wheelStandardMaterialPainted,
      flopApplied:wheelFlopApplied,
      tireReliefApplied,
      researchApplied:wheelPaintColorResearchApplied,
      researchRejected:{...wheelPaintColorResearchRejected},
      researchAppliedUuids:wheelResearchAppliedUuids,
      lipFallbackUuids:wheelLipResearchUuids,
    });
  }
  const stockWheelAssets = stockWheelAssetInventory(root);
  stockWheelAssetInventories.set(variantMode || String(stockWheelAssetInventories.size), stockWheelAssets);
  if (variantMode === 'physical') {
    viewerEvent('wheel-arch-suppression', '', { profiles: wheelArchSuppressionProfiles });
    viewerEvent('wheel-paint-application', '', {
      appliedMeshCount: stockWheelAssets.wheelPaintAppliedMeshCount,
      routableMeshCount: stockWheelAssets.wheelPaintRoutableMeshCount,
      unresolvedMeshCount: stockWheelAssets.wheelPaintUnroutedMeshCount,
      noColorMeshCount: stockWheelAssets.wheelPaintNoColorMeshCount,
      groups: stockWheelAssets.wheelPaintAppliedGroups,
      colors: stockWheelAssets.wheelPaintAppliedColors,
      routeSources: stockWheelAssets.wheelPaintRouteSources,
      materialTokens: stockWheelAssets.wheelPaintMaterialTokens,
      finishAppliedMeshCount: stockWheelAssets.wheelPaintFinishAppliedMeshCount,
      finishMaterials: stockWheelAssets.wheelPaintFinishMaterials,
      finishCandidates: stockWheelAssets.wheelPaintFinishCandidates,
    });
    if (assemblyInfo) {
      const deepFront = Number(wheelArchSuppressionProfiles['deep-front-fenders'] || 0);
      const deepRear = Number(wheelArchSuppressionProfiles['deep-rear-body'] || 0);
      if (deepFront > 0 || deepRear > 0) {
        assemblyInfo.textContent += `
${t('info.wheel_arch_suppression', { front: deepFront, rear: deepRear })}`;
      }
    }
    if (assemblyInfo && stockWheelAssets.wheelStyleMeshCount > 0) {
      const colors = Object.keys(stockWheelAssets.wheelPaintAppliedColors).join(', ') || '-';
      assemblyInfo.textContent += `\n${t('info.wheel_paint_application', {
        applied: stockWheelAssets.wheelPaintAppliedMeshCount,
        routable: stockWheelAssets.wheelPaintRoutableMeshCount,
        wheelstyle: stockWheelAssets.wheelStyleMeshCount,
        unresolved: stockWheelAssets.wheelPaintUnroutedMeshCount,
        nocolor: stockWheelAssets.wheelPaintNoColorMeshCount,
        colors,
      })}`;
      if (stockWheelAssets.wheelPaintFinishAppliedMeshCount > 0) {
        const materials = Object.keys(stockWheelAssets.wheelPaintFinishMaterials).join(', ') || '-';
        const candidates = Object.keys(stockWheelAssets.wheelPaintFinishCandidates).join(' / ') || '-';
        assemblyInfo.textContent += `\n${t('info.wheel_paint_finish_application', {
          applied: stockWheelAssets.wheelPaintFinishAppliedMeshCount,
          materials,
          candidates,
        })}`;
      }
      assemblyInfo.classList.remove('hidden');
    }
  }
  let wheelCount = 0;
  if (wheelSource === 'source-verified') {
    // 原本4輪と原本タイヤを同定できる場合だけ、偽物を追加せずに描画する。
    // 車輪装着・Shader・Xbox外観が一致したことは意味しない。通常は既定OFF。
    // 段階に分けた表示の第 1 段はホイール・タイヤを外して描くので、全部そろった場面で照合する（2026-11-22）。
    if (!progressivePartsDeferred()) {
      const report = requireVerifiedWheelSource(root);
      window.__rmVerifiedSourceWheel = report;
      viewerEvent('source-wheel-coverage', variantMode || '', report);
    }
  } else if (wheelSource === 'proxy') {
    wheelCount = addInspectionWheels(root, activeVehicleAssembly(), variantMode);
  } else if (wheelSource === 'game-fit') {
    wheelCount = addGameDerivedWheelFit(root, activeVehicleAssembly(), variantMode);
    if (!wheelCount) {
      wheelCount = addInspectionWheels(root, activeVehicleAssembly(), variantMode);
      viewerEvent('game-fit-wheel-fallback', variantMode || '', {reason: 'validated WheelStyle pieces were incomplete'});
    }
  } else if (wheelSource === 'stock' && Number(stockWheelAssets.visibleTireLikeMeshCount || 0) === 0) {
    // r366：StockのFH6 WheelStyle幾何は復元済みのものを保全する。
    // 変換車両によっては有効なTire Meshがないため、
    // Rimを置換せず中立ゴムの代替だけを追加する。
    wheelCount = addNeutralTireFallbacks(root, activeVehicleAssembly(), variantMode, 'stock-tire-mesh-unavailable');
  }
  // 実WheelPaint/Tire原本Shader系統の材質解決が終わった後だけ隔離する。
  // 生成器の中立GLBを流用しない。通常起動は変更なし。
  // R側専用原本はGameDBの4輪Stockではない。既存アセンブリ内部に
  // 派生した他輪があっても、右輪の単体研究以外へ表示・転用しない。
  const tireRightSource = renderContract?.pr76_tire_corpus_research?.requested_original_tire_model_name;
  if (typeof tireRightSource === 'string' && tireRightSource.startsWith('R_')
      && (!wheelTireInspectionScope
          || !['front_right', 'rear_right'].includes(wheelTireInspectionScope.corner))) {
    throw new Error('右側専用TireR原本は右輪の研究撮影だけで表示します。通常四輪Stockへの代用は禁止');
  }
  if (wheelTireInspectionScope) {
    const isolation = isolateFinalWheelTireScene(root, wheelTireInspectionScope);
    viewerEvent('wheel-tire-final-scene-isolation', '', isolation);
  }
  // 部品の陰の画像（Carbin の AOMapInfo。2026-11-29）
  applyPartAoMaterials(root);
  applyGroundShadowCasterFlags(root);
  return {
    root,
    paintMaterials: variantPaintList,
    glassMaterials: variantGlassList,
    stockWheelAssets,
    counts: { paintCount, glassCount, meshCount, wheelCount, liveryOverlayCount },
  };
}

// 材質モードのプレビューは同じ検証済み原本GLB・Mask・Paintを使用する。
// 初回Paintの前に未使用の比較・Probeモードまで生成する必要はない。
function ensureVariantRoot(variantMode) {
  if (variantRoots.has(variantMode)) return variantRoots.get(variantMode);
  if (!MATERIAL_MODES.includes(variantMode) || !variantSourceModel) return null;
  const start = performance.now();
  const variant = buildVariantRoot(
    variantSourceModel, variantSourceProjectionBounds,
    variantSourcePaintTexture, variantSourceMasks, variantMode,
  );
  variant.root.visible = false;
  variantRoots.set(variantMode, variant.root);
  variantCounts.set(variantMode, variant.counts);
  variantPaintMaterials.set(variantMode, variant.paintMaterials);
  variantGlassMaterials.set(variantMode, variant.glassMaterials);
  paintMaterials.push(...variant.paintMaterials);
  glassMaterials.push(...variant.glassMaterials);
  scene.add(variant.root);
  timings.variantBuildMs = Math.round((Number(timings.variantBuildMs) || 0) + performance.now() - start);
  return variant.root;
}

async function reportViewerDisplayProfile() {
  // 初回保存プロファイルにも含めるため、明示指定されたPNG計測の終了を待つ。
  if (viewerDisplayReportSaved || !Number.isFinite(timings.firstPaintOpportunity) || !atlasPngProbeFinished) return;
  const nativeApi = window.pywebview?.api;
  if (!nativeApi?.report_viewer_display_profile) return;
  try {
    const response = await nativeApi.report_viewer_display_profile({
      // 転送するのは処理段階の時間とモード識別子のみ。
      // パス・Hardware ID・Paint幾何・色・C_liveryペイロードは含めない。
      format: 'lo4fh6_viewer_display_profile_v1',
      timings_ms: {...timings},
      initial_variant_count: Number(timings.initialVariantCount || 0),
      loaded_variant_count: variantRoots.size,
    });
    viewerDisplayReportSaved = Boolean(response?.ok);
  } catch (error) {
    // Profile計測の失敗でViewerのPaint表示を妨げない。
    console.warn('Viewer display timing report was not saved.', String(error?.message || error));
  }
}


// 原本Stock GLBは既存Viewerの同じrenderer/灯光/カメラ/描画ループを使用する。
// C_liveryやGPU Paintを要求する製品Liveryセッションとは独立した研究入口。
// 原本GLBの材質を一律カラー/簡易シェーダへ置換しない。
let stockOnlyGpuSession = null;
async function loadVerifiedStockBody(runtime) {
  if (wheelTireInspectionScope) throw new Error('Wheel/Tire完成画質検証は通常Viewer材質・ペイント処理を通すセッションだけに限定します');
  const contract = runtime?.stock_body_only;
  if (!runtime.local_mesh
      || contract?.format !== 'lo4fh6_source_stock_body_webgl2_session_v1'
      || contract.livery_present !== false
      || runtime.gpu_livery_runtime?.available) {
    throw new Error('原本Stock車体の署名済みWebGL2入力が不完全です');
  }
  const expectedSha = String(contract.glb_sha256 || '');
  if (!/^[a-f0-9]{64}$/.test(expectedSha)) {
    throw new Error('原本Stock GLBのSHA署名がありません');
  }
  phase('assets', t('phase.assets'));
  const response = await fetch('./api/local-mesh', {signal:loadAbort.signal, cache:'no-store'});
  if (!response.ok) throw new Error('原本Stock GLBのHTTP取得に失敗: ' + response.status);
  const buffer = await response.arrayBuffer();
  const digestBytes = new Uint8Array(await crypto.subtle.digest('SHA-256', buffer));
  const digest = [...digestBytes].map(n => n.toString(16).padStart(2, '0')).join('');
  if (digest !== expectedSha) throw new Error('Stock GLBのHTTP受信SHAが元署名と不一致です');
  const gltf = adaptFirstpartyChassisMetadata(await newGltfLoader().parseAsync(buffer, ''));
  if (viewerDisposed) return;
  const original = trackObjectResources(gltf.scene);
  if (!original) throw new Error('原本Stock GLBに3Dシーンがありません');
  sourceWheelMaterialAudit.declared = sourceWheelDeclaredMaterialClaims(gltf);
  if (sourceWheelMaterialAudit.declared.signedWheelPrimitives > 0) {
    const reconciled = await reconcileLoadedSourceWheelMaterials(gltf);
    sourceWheelMaterialAudit.glb = countVerifiedSourceWheelMaps(original);
    if (!signedWheelSceneReconciled(reconciled, sourceWheelMaterialAudit.declared, sourceWheelMaterialAudit.glb)) {
      throw new Error('原本Stock Wheelの署名済み材質がGLTFLoaderで保持されていません: '
        + String(reconciled?.reason || 'primitive count mismatch'));
    }
  }
  preparePartControls(original.userData?.lo4_part_options);
  let visibleMeshes = 0;
  let glassCount = 0;
  original.traverse(child => {
    if (!child.isMesh) return;
    const category = meshCategory(child);
    child.userData.lo4_base_visible = category !== 'hidden';
    child.visible = child.userData.lo4_base_visible && meshPartVisible(child);
    if (child.visible) {
      visibleMeshes++;
      if (category === 'glass') glassCount++;
      // 画面の床だけが描かれた状態をStock車体GPU成功にしない。
      // 元の原本Wheel/Glass等の描画フックは保持し、呼出し数のみ別途計測。
      const existingBeforeRender = child.onBeforeRender;
      child.onBeforeRender = function(...args) {
        if (stockOnlyGpuSession) stockOnlyGpuSession.submittedBodyMeshes++;
        if (typeof existingBeforeRender === 'function') {
          return existingBeforeRender.apply(this, args);
        }
      };
    }
  });
  if (!visibleMeshes) throw new Error('原本Stock GLBに可視車体メッシュがありません');
  original.updateMatrixWorld(true);
  // C_liveryを合成せず、第一者GLBに入っている材質をそのままViewerの物理経路へ。
  materialMode = 'physical';
  materialModeSelect.value = 'physical';
  materialModeSelect.disabled = true;
  compareMode = 'off';
  compareModeSelect.value = 'off';
  compareModeSelect.disabled = true;
  if (sectionFilterSelect) sectionFilterSelect.disabled = true;
  paintMaterials = [];
  glassMaterials = [];
  variantRoots = new Map([['physical', original]]);
  variantCounts = new Map([['physical', {meshCount:visibleMeshes, paintCount:0,
                                            glassCount, wheelCount:0}]]);
  variantPaintMaterials = new Map();
  variantGlassMaterials = new Map();
  inspectionWheelGroups = new Map();
  stockWheelAssetInventories = new Map();
  model = original;
  scene.add(original);
  applyLightProfile(materialMode);
  if (!studioEnvironmentTarget) createStudioEnvironment(environmentMode, reflectionAngle);
  modelBounds = stableInspectionBounds(original);
  if (!modelBounds || modelBounds.isEmpty()) throw new Error('原本Stock GLBの車体境界が不正です');
  cameraFrameBounds = visibleCarCameraBounds(original, modelBounds);
  floor.position.y = inspectionFloorY(activeVehicleAssembly(), modelBounds.min.y) - 0.018;
  contactShadowCatcher.position.y = floor.position.y + 0.0025;
  configureGroundShadow(modelBounds);
  frameModel(cameraFrameBounds);
  updateCompareControls();
  updateFinishInfo();
  phase('scene', t('phase.scene'));
  stockOnlyGpuSession = {
    carId: contract.car_id, modelCode:contract.model_code,
    signedGlbSha256: expectedSha, visibleMeshes, glassCount, submittedBodyMeshes:0,
    // この研究用Stock GLBでは、確認済みGUI/FEOW全機能の受入は主張しない。
    productWheelFeowAccepted:false, xboxApproved:false,
  };
  modelReady = true;
  viewerEvent('stock-body-source-ready', '', stockOnlyGpuSession);
  requestRender();
}

// ---- 同じ車の次のペイントへの差し替え（ページを読み直さない。2026-11-19）----
// Python（窓の使い回し）が、同じ車体の GLB（同じファイル）の次のペイントの出力を同じサーバーに読み込んでから呼ぶ。
// 場面・材質・ペイントは、読み直したときと同じ loadPackage の手順で、新しい目録と同じ車体の GLB のデータから作り直す。
// 使い回すのは車体の GLB のデータ（転送を省く）と、Three.js のシェーダー（前の材質を新しい場面の最初の 1 枚の後に
// 捨てるので、同じ材質の設定のシェーダーをそのまま使う）だけ。差し替えの間は、前のペイントの最後の 1 枚を見せたままにする。
// 受け付けられないとき（読み込み・描画の途中、特別な表示、URL の設定の違い）は受け付けないと返し、
// Python が従来どおりページを読み直す。差し替えの途中で失敗したときは、新しい URL でページを読み直す。
let paintSwapInProgress = false;
// 別の車への入れ替え（2026-11-23）：同じ差し替えの道で、車体の GLB を読み直して場面を入れ替える。シェーダー（programKeepers）・
// GPU の状態・覆いの仕組み・環境・床はページに残る。初めての車は、Python が段階に分けて渡す（paint → first → … → complete）。
let carSwapInProgress = false;
let paintSwapPreloaded = null;
let paintSwapRetired = null;
// 同じ車の差し替えで持ち越すテクスチャ（覆い 3 枚。目録の file_sha256 が同じときだけ使う。2026-11-20）。
// 飾りの画像と見え方（sourceBodyTrimTextures・sourceBodyTrimTextureViews）は、名前が中身の SHA なので、そのまま持ち越す。
let paintSwapCarriedTextures = null;

// ---- 段階に分けた表示（2026-11-22）----
// 初めて開く車は、Python が準備の途中の段から渡す（目録の inspection_runtime.progressive の stage）。
// - paint：車体の形はまだ。ペイントの画像を GPU で作り、覆いと一緒に GPU へ送っておき、次の段を待つ（描かない）。
// - first：車体の形と塗装。後から足す部品（ホイール・タイヤ・ブレーキ）を外して、隠した画面に 1 枚だけ描く
//   （2026-11-28 から画面には出さない。updateProgressiveCanvasVisibility）。
// - parts：部品の色まで。同じ GLB のまま材質を作り直して当て直す（ホイール・タイヤ・ブレーキはまだ外す）。Python は
//   タイヤの段がまだ終わっていないときだけこの段を渡す（終わっていれば、部品の色も complete で 1 回に足す）。
// - complete：全部。全部そろった目録と GLB で場面を作り直す。
// 次の段は api/progressive で待ち、来たらページを開き直さずに足す（2026-11-23）：新しい部品の組を場面の外で作り、
// 新しく要るシェーダーと画像を描画の合間に 1 つずつ作ってから、1 枚の描画の前に入れ替える（refreshProgressiveStage）。
// 覆い・ペイントの画像・車体の形（GPU へ送り済みの物）・シェーダーは使い回す。全部そろって描けたら、その 1 枚で
// 画面を見せ、first-view と ready を続けて出す（撮影の道具・6 方向・画像の保存は ready の後。2026-11-28 から、
// 段に分けて渡された車も、最初から全部そろっていた車も同じ）。
// 'paint'：ペイントの画像だけ（車体はまだ）／'first'：車体の形と塗装だけ／'parts'：部品の色まで（ホイール・タイヤは
// まだ）／'complete'：全部
let progressiveStage = 'complete';
let progressiveGeneration = 0;
// 次の段を今の場面を描いたまま足している間（2026-11-23）。読み込みの段の表示（phase）で状態の文を変えない。
let progressiveStagedLoad = false;
// 最後に読み込んだ下地の細部の画像の出所（次の段で同じなら読み直さない）
let loadedDetailTextureKey = '';
let progressiveRefreshInProgress = false;
let firstViewReported = false;
let progressiveCompleteWaiters = [];
const PROGRESSIVE_PENDING_PART_TYPES = new Set(['WheelStyle', 'Tire', 'Brakes']);

function progressivePending() {
  return progressiveStage !== 'complete' || progressiveRefreshInProgress;
}

// ホイール・タイヤ・ブレーキを、まだ外して描く段か（first・parts）
function progressivePartsDeferred() {
  return progressiveStage === 'first' || progressiveStage === 'parts';
}

// 渡されている車体の GLB の識別（目録の local_mesh_id）。段が変わっても同じなら、受け取った GLB を使い回す。
let currentLocalMeshId = '';

// ---- 全部そろってから画面に出す（2026-11-28）----
// 段の作り（形の段を先に・タイヤの段を並べる・GLB を先に頼む）はそのまま使うが、途中の段（first・parts と、
// 次の段を足している間）の場面は画面に出さない。描画の画面（canvas）を隠したまま 1 枚だけ描いて、シェーダー・
// 画像・影の段を温めておき、全部そろった場面の最初の 1 枚で画面を見せる（合図 first-view と ready を続けて出す）。
// 隠している間は、読み込みの表示（状態の文）だけを出し、続けて描かない（自動回転も止める）。
let progressiveCanvasHidden = false;

function updateProgressiveCanvasVisibility() {
  const hidden = progressivePending();
  if (!hidden) releaseProgressiveFreezeFrame();
  if (hidden === progressiveCanvasHidden) return;
  progressiveCanvasHidden = hidden;
  viewport?.classList.toggle('progressive-stage-hidden', hidden);
}

// 同じ窓で初めての別の車へ段に分けて入れ替えるとき（2026-11-28）：新しい車が全部そろうまで、前の車の最後の
// 1 枚を止まった絵として重ねて出す。WebGL の画面は描いた後に中身が残らない（preserveDrawingBuffer を使わない）ので、
// 前の車の場面をもう 1 回描き、同じ処理の中で 2D の画面へ写す。重ねた絵は高さを窓に合わせ、横は中央に置く
// （視点の縦の画角が同じなので、窓の大きさを変えても車の位置と大きさは描いたときと同じ見え方）。
let progressiveFreezeCanvas = null;

function captureProgressiveFreezeFrame() {
  releaseProgressiveFreezeFrame();
  if (!modelReady || !firstFrameReady || !canvas.width || !canvas.height) return false;
  try {
    renderSelectedMode(performance.now());
    setVariantVisibility(null);
    const frozen = document.createElement('canvas');
    frozen.width = canvas.width;
    frozen.height = canvas.height;
    frozen.className = 'progressive-freeze-frame';
    frozen.setAttribute('aria-hidden', 'true');
    const context = frozen.getContext('2d');
    if (!context) return false;
    context.drawImage(canvas, 0, 0);
    canvas.insertAdjacentElement('afterend', frozen);
    progressiveFreezeCanvas = frozen;
    return true;
  } catch (_error) {
    // 写せなければ、今までどおり前の車の画面を残す（段の途中は状態の文だけになる）
    setVariantVisibility(null);
    releaseProgressiveFreezeFrame();
    return false;
  }
}

function releaseProgressiveFreezeFrame() {
  const frozen = progressiveFreezeCanvas;
  if (!frozen) return;
  progressiveFreezeCanvas = null;
  frozen.remove();
  // 画素の入れ物を手放す
  frozen.width = 0;
  frozen.height = 0;
}

// 全部そろって描けるまで待つ（6 方向・画像の保存から使う）。ページを捨てたら false。
function waitForCompleteStage() {
  if (!progressivePending() && firstFrameReady) return Promise.resolve(true);
  return new Promise(resolve => progressiveCompleteWaiters.push(resolve));
}

function settleCompleteStageWaiters(value) {
  const waiters = progressiveCompleteWaiters;
  progressiveCompleteWaiters = [];
  for (const resolve of waiters) resolve(value);
}

// 第 1 段：後から足す部品（ホイール・タイヤ・ブレーキ）を場面から外す。外した数を返す。
function removeProgressivePendingParts(root) {
  const pending = [];
  root.traverse(child => {
    if (!child.isMesh) return;
    const partType = String(child.userData?.lo4_part_type || child.geometry?.userData?.lo4_part_type || '');
    if (PROGRESSIVE_PENDING_PART_TYPES.has(partType)) pending.push(child);
  });
  for (const mesh of pending) mesh.parent?.remove(mesh);
  return pending.length;
}

// 次の段を待つ（api/progressive）。新しい段になったら true。ページを捨てた・段が変わった（差し替えなど）ら false。
// サーバーと話せなければ読み直す（全部そろった中身で開き直す）。
async function waitForNextStage(stage, generation) {
  let failures = 0;
  while (!viewerDisposed && progressiveStage === stage && progressiveGeneration === generation) {
    let state = null;
    try {
      const response = await fetch(`./api/progressive?after=${generation}`, {cache: 'no-store', signal: loadAbort.signal});
      if (!response.ok) throw new Error('progressive-http-' + response.status);
      state = await response.json();
      failures = 0;
    } catch (_error) {
      if (viewerDisposed) return false;
      failures += 1;
      if (failures >= 5) {
        window.location.reload();
        return false;
      }
      await new Promise(resolve => window.setTimeout(resolve, 500));
      continue;
    }
    if (progressiveStage !== stage || progressiveGeneration !== generation) return false;
    if (Number(state?.generation) > generation) return true;
  }
  return false;
}

// 初めて開くページの 1 段目の温めの間に、次の段を待つ（2026-12-01）。3960・4354 では隠したままの 1 段目の温めで
// シェーダーの出来上がりを 0.65 秒待ち、その間に準備が終わっても全部の段を始めなかった（1 段目の 1 枚を描いてから
// 次の段を求めていた）。温めと並べて api/progressive を求め、次の段が来たら arrived を真にする（温めを打ち切る合図）。
// 前の車・前のペイントの資源を持つ入れ替え（paintSwapInProgress・paintSwapRetired）では使わない（それを捨てるのは
// 新しい場面の最初の 1 枚なので、1 枚を飛ばすと捨てる順が変わる）。stop() で問い合わせを止める。
function watchNextStageDuringFirstWarm() {
  const watch = {arrived: false, stop: () => {}};
  if (!progressivePartsDeferred() || paintSwapInProgress || paintSwapRetired) return watch;
  const stage = progressiveStage;
  const generation = progressiveGeneration;
  const controller = new AbortController();
  let stopped = false;
  watch.stop = () => {
    stopped = true;
    controller.abort();
  };
  const signal = typeof AbortSignal.any === 'function' ? AbortSignal.any([loadAbort.signal, controller.signal])
    : controller.signal;
  void (async () => {
    while (!stopped && !viewerDisposed && progressiveStage === stage && progressiveGeneration === generation) {
      try {
        const response = await fetch(`./api/progressive?after=${generation}`, {cache: 'no-store', signal});
        if (!response.ok) return;
        const state = await response.json();
        if (stopped) return;
        if (Number(state?.generation) > generation) {
          watch.arrived = true;
          return;
        }
      } catch (_error) {
        // 止めた・話せない：温めはそのまま続け、1 枚を描いた後に今までどおり待つ
        return;
      }
    }
  })();
  return watch;
}

// 1 段目の温めを打ち切った（次の段が来た）とき：隠した 1 段目の 1 枚を描かずに、次の段の足し込みを始める
// （2026-12-01）。1 段目の場面は画面に出さない物なので、描かなくても見え方は変わらない。足し込み（staged）は
// 1 段目の場面の材質・資源を前の段として捨てる（その 1 枚が最初の 1 枚になる）。足し込みが場面を入れ替える
// （commitStagedScene）か作り直す（rebuildProgressiveStage）までは描かない（progressiveFirstFrameSkipped）。
let progressiveFirstFrameSkipped = false;

function skipProgressiveFirstFrame() {
  progressiveFirstFrameSkipped = true;
  // 隠した 1 枚を描いたときと同じく、描画の画面を隠す（全部そろった 1 枚で見せる）
  updateProgressiveCanvasVisibility();
  viewerEvent('progressive-first-frame-skipped', '', {progressive: {stage: progressiveStage, generation: progressiveGeneration}});
  setStatus(t(progressiveStage === 'parts' ? 'status.progressive_wheels' : 'status.progressive_pending'));
  void refreshProgressiveStage();
}

// 途中の段（first・parts）を描いた後：次の段を待ち、来たら場面を作り直す。
async function waitForProgressiveStage(stage, generation) {
  prewarmSwapMeshWorker();
  if (await waitForNextStage(stage, generation)) await refreshProgressiveStage();
}

// 車体の GLB を受け取る糸を、使う前に立てておく（2026-11-30。立てられなければ、受け取るときに今までどおり頼む）
function prewarmSwapMeshWorker() {
  try {
    swapMeshWorkerInstance();
  } catch (_error) {
    // 今までどおり、受け取るときに 1 回限りの糸で頼む
  }
}

// 第 0 段（車体の形はまだ）：ペイントの画像を GPU で作り、覆いと一緒に GPU へ送っておく。車体の形ができたら
// （次の段の目録）、その画像と覆いを持ち越して読み込み直す（作り直さない）。
async function preparePaintStage(runtime) {
  const generation = progressiveGeneration;
  prewarmSwapMeshWorker();
  const paintTexture = await buildPaintAtlasTexture(runtime);
  // 別の車への入れ替えで持ち越した覆いは、中身（SHA）が同じ物だけ使い回し、残りはここで捨てる（2026-11-23）
  const masks = await Promise.all([0, 1, 2].map(index => paintSwapMaskTexture(index, Boolean(paintSwapCarriedTextures))));
  if (paintSwapCarriedTextures) releaseUnusedCarriedTextures();
  for (const texture of [paintTexture, ...masks]) {
    if (texture?.isTexture) renderer.initTexture(texture);
  }
  const signature = paintAtlasSignature(renderContract);
  const shas = maskTextureShas(renderContract);
  reportViewerStage('paint_stage');
  viewerEvent('progressive-paint-stage', '', {generation});
  setStatus(t('status.progressive_shape'));
  if (!(await waitForNextStage('paint', generation))) return;
  const response = await fetch('./api/manifest', {cache: 'no-store', signal: loadAbort.signal});
  if (!response.ok) throw new Error(await response.text());
  const manifest = await response.json();
  paintSwapCarriedTextures = {
    masks: masks.map((texture, index) => (texture?.isTexture && shas[index] ? {texture, sha: shas[index], reused: false} : null)),
    paint: paintTexture,
  };
  paintSwapPreloaded = {manifest, paintTexture, paintSignature: signature};
  await loadPackage();
}

// 段階に分けた表示（2026-11-23）：次の段（部品の色、ホイール・タイヤ・ブレーキ）を、今の場面を描いたまま足す。
// 目録と GLB を受け取り、新しい部品の組を場面の外で作り（loadPackage の staged）、新しく要るシェーダーと画像を
// 描画の合間に 1 つずつ作ってから、1 枚の描画の前に入れ替える。作り直しの間も前の段の場面を描き続ける（回転は
// 止まらない）。足せなかったときは、前の段の場面を外して作り直す（rebuildProgressiveStage。それも失敗したら
// ページを読み直す）。
async function refreshProgressiveStage() {
  if (viewerDisposed || paintSwapInProgress || progressiveRefreshInProgress) return;
  progressiveRefreshInProgress = true;
  setStatus(t('status.progressive_applying'));
  reportViewerStage('progressive_refresh');
  let manifest;
  let meshBuffer;
  // 受け取り中の GLB（2026-11-30。受け取りを待たずに読み込みを始め、部品の画像の受け取り・変換を GLB の受け取りと
  // 並べる。以前は GLB を受け取り終えてから読み込みを始めていた）
  let meshBufferPending = null;
  try {
    const response = await fetch('./api/manifest', {cache: 'no-store', signal: loadAbort.signal});
    if (!response.ok) throw new Error('manifest-http-' + response.status);
    manifest = await response.json();
    if (!['parts', 'complete'].includes(manifest?.inspection_runtime?.progressive?.stage)) {
      throw new Error('progressive-stage-unexpected');
    }
    const meshId = String(manifest?.inspection_runtime?.local_mesh_id || '');
    if (meshId && meshId === currentLocalMeshId && lastMeshBuffer instanceof ArrayBuffer && lastMeshBuffer.byteLength) {
      // 車体の GLB は同じ（部品の色だけを足す段）。受け取った GLB と、その解析を使い回す
      meshBuffer = lastMeshBuffer;
    } else {
      meshBufferPending = fetchLocalMeshBuffer(loadAbort.signal);
      // 失敗は読み込みの中で受け取る（下で、足せなかったときと同じく作り直す・読み直す）
      meshBufferPending.catch(() => {});
    }
  } catch (error) {
    if (viewerDisposed) return;
    console.error(error);
    window.location.reload();
    return;
  }
  if (viewerDisposed) return;
  const sectionFilter = activeSectionFilter;
  const viewSettings = progressiveStageViewSettings();
  // 前の段の状態（足せなかったときに、場面を外して作り直す前に戻す）
  const previous = {renderContract, progressiveStage, progressiveGeneration, currentLocalMeshId, lastMeshBuffer,
    currentManifest, sourceMeshFinishVerifiedGroups, receivedWheelGlbAudit,
    wheelAuditGlb: sourceWheelMaterialAudit.glb, wheelAuditDeclared: sourceWheelMaterialAudit.declared};
  paintSwapCarriedTextures = carryPaintSwapTextures();
  paintSwapCarriedTextures.paint = variantSourcePaintTexture?.isTexture ? variantSourcePaintTexture : null;
  paintSwapPreloaded = {manifest, meshBuffer: meshBuffer || meshBufferPending, paintTexture: paintSwapCarriedTextures.paint,
    paintSignature: paintAtlasSignature(renderContract), sectionFilter, staged: true, viewSettings,
    reuseGeometryFrom: pristineMeshGltf?.gltf || null};
  window.clearTimeout(paintSwapTimer);
  paintSwapTimer = window.setTimeout(() => {
    if (progressiveRefreshInProgress) window.location.reload();
  }, viewerLoadTimeoutMs);
  viewerEvent('progressive-refresh-started', '', {meshBytes: meshBuffer ? meshBuffer.byteLength : null, incremental: true,
    meshPending: !meshBuffer});
  progressiveStagedLoad = true;
  let committed = false;
  try {
    committed = await loadPackage();
  } catch (error) {
    if (viewerDisposed) return;
    console.error(error);
    viewerEvent('progressive-incremental-fallback', String(error?.message || error));
  } finally {
    progressiveStagedLoad = false;
  }
  if (viewerDisposed || committed === true) return;
  if (!meshBuffer) {
    try {
      meshBuffer = await meshBufferPending;
    } catch (error) {
      if (viewerDisposed) return;
      console.error(error);
      window.location.reload();
      return;
    }
    if (viewerDisposed) return;
  }
  releaseProgressiveWarmResources();
  // 足せなかった（表示の設定が変わった・途中で失敗した）：前の段の状態に戻し、場面を外して作り直す
  Object.assign(sourceWheelMaterialAudit, {glb: previous.wheelAuditGlb, declared: previous.wheelAuditDeclared});
  ({renderContract, progressiveStage, progressiveGeneration, currentLocalMeshId, lastMeshBuffer, currentManifest,
    sourceMeshFinishVerifiedGroups, receivedWheelGlbAudit} = previous);
  await rebuildProgressiveStage(manifest, meshBuffer, sectionFilter);
}

// 段階に分けた表示で足せなかったとき（2026-11-22 の作り方）：前の段の場面を外し、次の段の目録と GLB で作り直す
// （swapPaint と同じ手順。ペイントは同じなので作り直さない）。作り直しの間は前の段の最後の 1 枚を見せたままにする。
async function rebuildProgressiveStage(manifest, meshBuffer, sectionFilter) {
  if (viewerDisposed) return;
  progressiveFirstFrameSkipped = false;
  const cameraPose = progressiveCameraPose();
  paintSwapCarriedTextures = carryPaintSwapTextures();
  paintSwapCarriedTextures.paint = variantSourcePaintTexture?.isTexture ? variantSourcePaintTexture : null;
  const retired = retirePaintResources();
  for (const root of variantRoots.values()) scene.remove(root);
  releaseRetiredPaintData(retired);
  paintSwapRetired = retired;
  paintSwapInProgress = true;
  modelReady = false;
  firstFrameReady = false;
  sourceMeshFinishVerifiedGroups = null;
  receivedWheelGlbAudit = null;
  sourceWheelMaterialAudit.glb = 0;
  sourceWheelMaterialAudit.declared = null;
  sourceWheelMaterialAudit.variants = new Map();
  sourceWheelMaterialAudit.delivered = false;
  inspectionWheels = null;
  pendingCameraViewFrame = null;
  loadedPartOptionKeys.clear();
  variantCounts = new Map();
  sourceBodyTrimTextureFailures = 0;
  model = null;
  paintSwapPreloaded = {manifest, meshBuffer, paintTexture: paintSwapCarriedTextures.paint,
    paintSignature: paintAtlasSignature(renderContract), cameraPose, sectionFilter};
  window.clearTimeout(paintSwapTimer);
  paintSwapTimer = window.setTimeout(() => {
    if (paintSwapInProgress) window.location.reload();
  }, viewerLoadTimeoutMs);
  viewerEvent('progressive-rebuild-started', '', {meshBytes: meshBuffer.byteLength});
  try {
    await loadPackage();
  } catch (error) {
    console.error(error);
  }
  if (!modelReady) {
    window.clearTimeout(paintSwapTimer);
    paintSwapInProgress = false;
    progressiveRefreshInProgress = false;
    window.location.reload();
  }
}

// 次の段を足している間に変わると、場面の外で作った材質が今の表示と合わなくなる表示の設定（変わったら足さずに
// 作り直す）。自動回転・面の選び方・ホイールの表示は、入れ替えの時点の値を使うので含めない。
function progressiveStageViewSettings() {
  return JSON.stringify([materialMode, glassMode, environmentMode, reflectionAngle, reflectionStrengthExplicit,
    reflectionStrength, renderQuality, aaMode, compareMode, displayPreset, demoMosaicBody?.checked === true]);
}

// 利用者が視点を動かしていれば、その視点（足した後もその視点のまま描く。動かしていなければ null で、全部そろった
// 車に合わせ直す）。
function progressiveCameraPose() {
  // 途中の段を隠している間は、利用者は視点を動かせない（全部そろった車に合わせ直す）
  if (progressiveCanvasHidden) return null;
  return cameraMovedFromHome() ? {
    position: camera.position.clone(), quaternion: camera.quaternion.clone(), up: camera.up.clone(),
    target: controls.target.clone(),
  } : null;
}

// ---- 段の足し込みの下ごしらえ（2026-11-23）----
// 影の段のシェーダーを作るために作った材質（入れ替えの最初の 1 枚の後に捨てる。先に捨てると、そのシェーダーが
// 捨てられる）と、影の段と同じ色空間・トーンの写し方でシェーダーを作るための小さな描画先。
let progressiveWarmMaterials = [];
let progressiveWarmTarget = null;
// 最初の 1 枚の前に、場面のシェーダーをまとめて作っている間（作りかけの場面を描かない。2026-11-30）
let sceneWarmInProgress = false;

function releaseProgressiveWarmResources() {
  for (const material of progressiveWarmMaterials) material.dispose();
  progressiveWarmMaterials = [];
}

// 新しい部品の組を、今の組と同じ材質の種類（'physical' と表示中の材質）で、場面の外に作る。組の作り
// （buildVariantRoot）はホイールの原本の照合の記録と、ホイールの部品の一覧へ書くので、作る間だけ新しい入れ物に
// 替える（今描いている組の記録・知らせを変えない）。入れ替えるときに、作った入れ物を使う。
function buildStagedVariantRoots(sourceModel, projectionBounds, paintTexture, masks) {
  const modes = [...variantRoots.keys()];
  if (!modes.includes('physical')) modes.unshift('physical');
  if (!wheelTireInspectionScope && !modes.includes(materialMode)) modes.push(materialMode);
  const built = {roots: new Map(), counts: new Map(), paint: new Map(), glass: new Map(), auditVariants: new Map(),
    inventories: new Map(), sourceModel, projectionBounds, paintTexture, masks};
  const liveAudit = sourceWheelMaterialAudit.variants;
  const liveInventories = stockWheelAssetInventories;
  sourceWheelMaterialAudit.variants = built.auditVariants;
  stockWheelAssetInventories = built.inventories;
  const start = performance.now();
  try {
    for (const mode of modes) {
      const variant = buildVariantRoot(sourceModel, projectionBounds, paintTexture, masks, mode);
      variant.root.visible = false;
      built.roots.set(mode, variant.root);
      built.counts.set(mode, variant.counts);
      built.paint.set(mode, variant.paintMaterials);
      built.glass.set(mode, variant.glassMaterials);
    }
  } finally {
    sourceWheelMaterialAudit.variants = liveAudit;
    stockWheelAssetInventories = liveInventories;
  }
  timings.variantBuildMs = Math.round((Number(timings.variantBuildMs) || 0) + performance.now() - start);
  return built;
}

// 入れ替えた後に描く部品（表示中の材質の組と、比べの相手）のうち、見える部品。
function stagedVisibleMeshes(built) {
  const modes = new Set([materialMode]);
  const partner = comparePartner(materialMode);
  if (effectiveCompareMode() !== 'off' && partner) modes.add(partner);
  const meshes = [];
  const walk = (object, visible) => {
    const shown = visible && object.visible;
    if (!shown) return;
    if (object.isMesh) meshes.push(object);
    for (const child of object.children) walk(child, shown);
  };
  for (const mode of modes) {
    const root = built.roots.get(mode);
    for (const child of root?.children || []) walk(child, true);
  }
  return meshes;
}

function geometryProgramSignature(geometry) {
  return Object.keys(geometry?.attributes || {}).sort().join(',')
    + '|' + Object.keys(geometry?.morphAttributes || {}).sort().join(',');
}

// 影の段で Three.js が部品の材質の代わりに使う材質と同じ形の物（WebGLShadowMap の getDepthMaterial と同じ値）。
const SHADOW_DEPTH_SIDE = {[THREE.FrontSide]: THREE.BackSide, [THREE.BackSide]: THREE.FrontSide,
  [THREE.DoubleSide]: THREE.DoubleSide};
function shadowDepthMaterialLike(material) {
  const depth = new THREE.MeshDepthMaterial();
  depth.side = material.shadowSide !== null && material.shadowSide !== undefined
    ? material.shadowSide : SHADOW_DEPTH_SIDE[material.side];
  depth.alphaMap = material.alphaMap;
  depth.alphaTest = material.alphaToCoverage === true ? 0.5 : material.alphaTest;
  depth.map = material.map;
  depth.clipShadows = material.clipShadows;
  depth.clippingPlanes = material.clippingPlanes;
  depth.clipIntersection = material.clipIntersection;
  depth.displacementMap = material.displacementMap;
  depth.displacementScale = material.displacementScale;
  depth.displacementBias = material.displacementBias;
  return depth;
}

// WebGLShadowMap の getDepthMaterial が、部品の材質ごとに別の影の段の材質を作る条件と同じ。
function shadowDepthMaterialIsUnique(material) {
  return (renderer.localClippingEnabled && material.clipShadows === true && Array.isArray(material.clippingPlanes)
      && material.clippingPlanes.length !== 0)
    || Boolean(material.displacementMap && material.displacementScale !== 0)
    || Boolean(material.alphaMap && material.alphaTest > 0)
    || Boolean(material.map && material.alphaTest > 0)
    || material.alphaToCoverage === true;
}

function materialTextures(material) {
  const found = new Set();
  for (const value of Object.values(material)) if (value?.isTexture) found.add(value);
  for (const uniforms of [material.uniforms, material.userData?.lo4Uniforms]) {
    for (const uniform of Object.values(uniforms || {})) {
      for (const value of Array.isArray(uniform?.value) ? uniform.value : [uniform?.value]) {
        if (value?.isTexture) found.add(value);
      }
    }
  }
  return found;
}

// 描く材質のシェーダー（影の段の物も）と、まだ GPU へ渡していない画像を集める（温めの下ごしらえ）
function collectWarmWork(meshes) {
  const items = [];
  const seen = new Set();
  const textures = [];
  const seenTextures = new Set();
  const depthItems = new Map();
  const shadowsOn = renderer.shadowMap.enabled;
  for (const mesh of meshes) {
    for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      if (!material?.isMaterial || material.visible === false) continue;
      const signature = geometryProgramSignature(mesh.geometry);
      const key = material.uuid + '|' + signature;
      if (!seen.has(key)) {
        seen.add(key);
        items.push({mesh, material, depth: false});
      }
      // 影の段の材質は、Three.js が部品の材質ごとに別に作る物（透明の値で切る画像・変位・クリップを持つ材質）だけを
      // 作っておく。ほかの部品は 1 つの共有の材質で、そのシェーダーは最初に使ったときの形のまま（前の段で作り済み）。
      if (shadowsOn && mesh.castShadow && shadowDepthMaterialIsUnique(material)) {
        const depthKey = [material.shadowSide ?? SHADOW_DEPTH_SIDE[material.side], material.alphaTest > 0,
          material.alphaToCoverage === true, material.map ? material.map.channel : -1,
          material.alphaMap ? material.alphaMap.channel : -1, Boolean(material.displacementMap), signature].join('|');
        if (!depthItems.has(depthKey)) depthItems.set(depthKey, {mesh, material, depth: true});
      }
      for (const texture of materialTextures(material)) {
        if (seenTextures.has(texture)) continue;
        seenTextures.add(texture);
        const properties = renderer.properties.has(texture) ? renderer.properties.get(texture) : null;
        if (!properties?.__webglInit) textures.push(texture);
      }
    }
  }
  items.push(...depthItems.values());
  return {items, textures};
}

// 場面を描く描画先（AA の描画先があれば、それ）。シェーダーは描画先で形が変わる（色空間・トーンの写し方）ので、
// 温めも同じ描画先で作る（2026-11-30。null で作ると、描くときに別の形でもう 1 回作っていた）
function warmColorTarget() {
  if (!shouldUsePresentationAA()) return null;
  try {
    ensurePresentationTarget();
  } catch (_error) {
    return null;
  }
  return presentationRenderTarget || null;
}

// 画面に出していない場面（初めて開く車の途中の段・全部そろう段、最初の 1 枚の前）のシェーダーと画像を、一度に作る
// （2026-11-30）。描いている場面が無いので、描画の合間を空けて 1 つずつ作る必要が無い。three.js の compile で全部の
// シェーダーを一度に頼み、出来上がり（WebGLProgram の isReady）を待つ間に画像を GPU へ渡す。1 描画に 1 つずつ作って
// 待つ形（warmStagedScene の合間の形）より、描画の合間を待たない分だけ短い。
// wholeScene が真なら、場面そのもの（今の組・床・接地の陰・AA の写し）も描くときと同じ形で作る。
async function warmAllAtOnce(items, textures, cancelled, wholeScene = false) {
  const stats = {materials: items.length, newPrograms: 0, textures: textures.length, gaps: 0, longestMs: 0, parallel: 1};
  const before = renderer.info.programs?.length || 0;
  const colorGroup = new THREE.Group();
  const depthGroup = new THREE.Group();
  const materials = [];
  for (const item of items) {
    const material = item.depth ? shadowDepthMaterialLike(item.material) : item.material;
    if (item.depth) progressiveWarmMaterials.push(material);
    const proxy = new THREE.Mesh(item.mesh.geometry, material);
    proxy.castShadow = item.mesh.castShadow;
    proxy.receiveShadow = item.mesh.receiveShadow;
    (item.depth ? depthGroup : colorGroup).add(proxy);
    materials.push(material);
  }
  const previousTarget = renderer.getRenderTarget();
  const started = performance.now();
  try {
    renderer.setRenderTarget(warmColorTarget());
    if (colorGroup.children.length) renderer.compile(colorGroup, camera, scene);
    if (wholeScene) {
      // 場面そのもの（床・接地の陰・影の光など、車の組の外の物も）を、描くときと同じ見え方の組で作る
      setVariantVisibility(materialMode);
      try {
        for (const set of [renderer.compile(shadowLightPrimingScene, camera, scene), renderer.compile(scene, camera)]) {
          for (const material of set || []) materials.push(material);
        }
      } finally {
        setVariantVisibility(null);
      }
      if (shouldUsePresentationAA() && presentationCompositeScene && presentationCompositeCamera) {
        renderer.setRenderTarget(null);
        for (const material of renderer.compile(presentationCompositeScene, presentationCompositeCamera) || []) {
          materials.push(material);
        }
      }
    }
    if (depthGroup.children.length) {
      // 影の段は描画先（影の画像）へ描くので、色空間とトーンの写し方を描画先と同じにして作る
      if (!progressiveWarmTarget) progressiveWarmTarget = new THREE.WebGLRenderTarget(1, 1);
      renderer.setRenderTarget(progressiveWarmTarget);
      renderer.compile(depthGroup, camera, scene);
    }
  } finally {
    renderer.setRenderTarget(previousTarget);
    colorGroup.clear();
    depthGroup.clear();
  }
  stats.newPrograms = Math.max(0, (renderer.info.programs?.length || 0) - before);
  const pending = new Set();
  for (const material of materials) {
    const program = renderer.properties.has(material) ? renderer.properties.get(material)?.currentProgram : null;
    if (program) pending.add(program);
  }
  stats.longestMs = Math.round(performance.now() - started);
  // シェーダーが出来上がるまでの間に、画像を GPU へ渡す（渡し終えたら、出来上がりを短い間隔で見る）
  for (;;) {
    const start = performance.now();
    while (textures.length && performance.now() - start < 24) renderer.initTexture(textures.shift());
    for (const program of pending) {
      if (typeof program.isReady !== 'function' || program.isReady()) pending.delete(program);
    }
    stats.longestMs = Math.max(stats.longestMs, Math.round(performance.now() - start));
    if (!pending.size && !textures.length) break;
    await new Promise(resolve => window.setTimeout(resolve, textures.length ? 0 : 2));
    if (cancelled()) return null;
    stats.gaps += 1;
  }
  // 作り終えたシェーダーの記録を読んでおく（最初に描くときの待ちを、ここで済ませる）
  for (const material of materials) {
    if (renderer.properties.has(material)) renderer.properties.get(material)?.currentProgram?.getUniforms?.();
  }
  return stats;
}

// 新しい組で描く材質のシェーダー（本体の段と影の段）と画像を、描画の合間に少しずつ作っておく。新しいシェーダーは
// 1 回の合間に 1 つだけ作り、作り終わるまで待つ（ANGLE の D3D11 では作成が並ばない。まとめて作ると、その間ずっと
// 描けない）。作り済みのシェーダーに当たる材質は、時間の枠の中で続けて調べる。cancelled() が真になったら止める。
// 画面に何も出していないとき（初めて開く車の段を隠している間）は、合間を空けずに一度に作る（warmAllAtOnce、2026-11-30）。
async function warmStagedScene(built, cancelled) {
  const {items, textures} = collectWarmWork(stagedVisibleMeshes(built));
  if (progressiveCanvasHidden || renderedFrames === 0) return warmAllAtOnce(items, textures, cancelled);
  const stats = {materials: items.length, newPrograms: 0, textures: textures.length, gaps: 0, longestMs: 0};
  const group = new THREE.Group();
  // 描画の合間（次の描画の直後）。窓が隠れて描画が止まっているときは、少し待って進める
  const nextGap = () => new Promise(resolve => {
    let done = false;
    const go = () => {
      if (done) return;
      done = true;
      window.setTimeout(resolve, 0);
    };
    window.requestAnimationFrame(go);
    window.setTimeout(go, 100);
  });
  while (items.length || textures.length) {
    await nextGap();
    if (cancelled()) return null;
    stats.gaps += 1;
    const start = performance.now();
    let compiledNew = false;
    while (items.length && !compiledNew && performance.now() - start < 6) {
      const item = items.shift();
      const material = item.depth ? shadowDepthMaterialLike(item.material) : item.material;
      if (item.depth) progressiveWarmMaterials.push(material);
      const proxy = new THREE.Mesh(item.mesh.geometry, material);
      proxy.castShadow = item.mesh.castShadow;
      proxy.receiveShadow = item.mesh.receiveShadow;
      group.add(proxy);
      const before = renderer.info.programs?.length || 0;
      const previousTarget = renderer.getRenderTarget();
      try {
        if (item.depth) {
          // 影の段は描画先（影の画像）へ描くので、色空間とトーンの写し方を描画先と同じにして作る
          if (!progressiveWarmTarget) progressiveWarmTarget = new THREE.WebGLRenderTarget(1, 1);
          renderer.setRenderTarget(progressiveWarmTarget);
        } else {
          renderer.setRenderTarget(warmColorTarget());
        }
        renderer.compile(group, camera, scene);
        if ((renderer.info.programs?.length || 0) > before) {
          compiledNew = true;
          stats.newPrograms += 1;
          // 作り終わるまで待つ（最初に使うときの待ちを、今の合間に済ませる）
          renderer.properties.get(material)?.currentProgram?.getUniforms?.();
        }
      } finally {
        renderer.setRenderTarget(previousTarget);
        group.remove(proxy);
      }
    }
    while (textures.length && performance.now() - start < 8) {
      renderer.initTexture(textures.shift());
    }
    stats.longestMs = Math.max(stats.longestMs, Math.round(performance.now() - start));
  }
  return stats;
}

// 場面の外で作った新しい組へ入れ替える（ここから最初の 1 枚までは同期）。前の組の資源は、新しい組の最初の 1 枚の
// 後に、新しい組で使わない物だけを捨てる（形・画像・シェーダーは使い回す）。
function commitStagedScene(built) {
  const retired = retirePaintResources();
  for (const root of variantRoots.values()) scene.remove(root);
  variantRoots = built.roots;
  variantCounts = built.counts;
  variantPaintMaterials = built.paint;
  variantGlassMaterials = built.glass;
  paintMaterials = [...built.paint.values()].flat();
  glassMaterials = [...built.glass.values()].flat();
  inspectionWheelGroups = new Map();
  stockWheelAssetInventories = built.inventories;
  sourceWheelMaterialAudit.variants = built.auditVariants;
  sourceWheelMaterialAudit.delivered = false;
  for (const root of built.roots.values()) scene.add(root);
  variantSourceModel = built.sourceModel;
  variantSourceProjectionBounds = built.projectionBounds;
  variantSourcePaintTexture = built.paintTexture;
  variantSourceMasks = built.masks;
  const resources = currentPaintSceneResources();
  const buffers = new Set();
  for (const geometry of resources.geometries) {
    for (const attribute of [...Object.values(geometry.attributes), geometry.index]) {
      const buffer = (attribute?.array || attribute?.data?.array)?.buffer;
      if (buffer) buffers.add(buffer);
    }
  }
  let bytes = 0;
  buffers.forEach(buffer => { bytes += buffer.byteLength; });
  resources.textures.forEach(texture => { bytes += textureGpuBytes(texture); });
  modelResourceBytes = Math.ceil(bytes);
  paintSwapRetired = retired;
  paintSwapInProgress = true;
  firstFrameReady = false;
  pendingCameraViewFrame = null;
  progressiveFirstFrameSkipped = false;
}

// 視点が、最後に合わせた位置（表示をリセットで戻る位置）から動いたか。自動回転の間は動いたものとする。
function cameraMovedFromHome() {
  if (controls.autoRotate) return true;
  return camera.position.distanceTo(homeCamera) > 1e-4 || controls.target.distanceTo(homeTarget) > 1e-4;
}

function maskTextureShas(contract) {
  const names = Array.isArray(contract?.files?.masks) ? contract.files.masks : [];
  const hashes = contract?.file_sha256 || {};
  return [0, 1, 2].map(index => {
    const sha = String(hashes[String(names[index] || '')] || '');
    return /^[0-9a-f]{64}$/.test(sha) ? sha : '';
  });
}

function carryPaintSwapTextures() {
  const shas = maskTextureShas(renderContract);
  return {masks: [0, 1, 2].map(index => {
    const texture = variantSourceMasks?.[index];
    return texture?.isTexture && shas[index] ? {texture, sha: shas[index], reused: false} : null;
  })};
}

// 覆いのテクスチャ。差し替えで、前のペイントの覆いと中身（SHA）が同じなら、読み込みと GPU への送りを省いて使い回す。
function paintSwapMaskTexture(index, swapping) {
  const carried = swapping ? paintSwapCarriedTextures?.masks?.[index] : null;
  const sha = maskTextureShas(renderContract)[index];
  if (carried?.texture && sha && carried.sha === sha) {
    carried.reused = true;
    return Promise.resolve(carried.texture);
  }
  // 覆いの画像は、受け取ったらすぐ GPU へ載せる（車体の GLB を待つ間に済ませる。2026-11-28）
  return loadTexture(`./api/local-render/mask/${index}`).then(texture => {
    if (!viewerDisposed) renderer.initTexture(texture);
    return texture;
  });
}

// 持ち越したのに使わなかった覆いを捨てる（差し替えの最初の 1 枚の後）。sceneTextures は今の場面の画像
// （currentPaintSceneResources().textures。呼んだ側が数え済みなら渡す）。
function releaseUnusedCarriedTextures(sceneTextures = null) {
  const carried = paintSwapCarriedTextures;
  paintSwapCarriedTextures = null;
  const unused = new Set();
  for (const item of carried?.masks || []) {
    if (item?.texture && !item.reused) unused.add(item.texture);
  }
  if (!unused.size) return 0;
  for (const texture of unused) trackedTextures.delete(texture);
  return releaseTextures(unused, sceneTextures || currentPaintSceneResources().textures);
}
let lastMeshBuffer = null;
let paintSwapTimer = 0;
// GPU で作ったペイントの画像のキャンバス（差し替えで前のペイントのものを捨てるとき、その WebGL を手放す）。
const gpuAtlasCanvases = new WeakSet();
// 差し替えで値が変わってよい URL の設定（ペイントごとの部品の選択と、窓を読み直すときに Python が付ける毎回違う印
// lo4fh6-load）。ほかの設定が違えば読み直す。
// 「車体・部品」の選択（body-kit・parts。2026-11-30）も変わってよい。同じ車種なら Python が今の選択を付けて渡し、
// 別の車種なら付けない（既定に戻す）。以前はこの 2 つが違うと入れ替えを断り、読み直して既定に戻っていた。
const PAINT_SWAP_VARIABLE_PARAMS = new Set(['part-selection', 'lo4fh6-load', 'body-kit', 'parts']);

// 表示の設定（URL から決まる値と、操作で変わる値）。最初の読み込みの直前から変わっていれば、読み直したときと
// 同じにならないので差し替えない（操作による変更の多くは URL にも書かれ、URL の比較でも分かる）。
function paintSwapViewSettings() {
  return JSON.stringify([materialMode, glassMode, environmentMode, reflectionAngle, reflectionStrengthExplicit,
    reflectionStrength, renderQuality, aaMode, compareMode, compareSplit, differenceGain, displayPreset,
    wheelsVisible]);
  // 自動回転の入・切は比べない（2026-12-09）。入・切は Viewer の設定に保存されて読み直しても同じになり、差し替えは
  // 回したまま視点を持ち越す。以前は回し始めた後の差し替えを断って読み直し、視点・開け閉めが初めに戻っていた
}
let paintSwapInitialViewSettings = null;

function emptyResourceSets() {
  return {geometries: new Set(), materials: new Set(), textures: new Set(), skeletons: new Set()};
}

function addMaterialTextures(material, into) {
  for (const value of Object.values(material)) {
    if (value?.isTexture) into.textures.add(value);
  }
  // 車体の材質の独自の uniform は material.userData.lo4Uniforms に持っている。
  for (const uniforms of [material.uniforms, material.userData?.lo4Uniforms]) {
    for (const uniform of Object.values(uniforms || {})) {
      for (const value of Array.isArray(uniform?.value) ? uniform.value : [uniform?.value]) {
        if (value?.isTexture) into.textures.add(value);
      }
    }
  }
}

// 集め先ごとの、画像を数え済みの材質（同じ材質は多くの部品で共有している。数え直さない。2026-11-28 の 3 回目）。
// 集め先の materials とは別に持つ（初めの控えから入れた材質は、画像を数えていない）。
const countedMaterialTextures = new WeakMap();

function addObjectResources(object, into) {
  if (object.geometry?.isBufferGeometry) into.geometries.add(object.geometry);
  let counted = countedMaterialTextures.get(into);
  if (!counted) countedMaterialTextures.set(into, counted = new Set());
  for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
    if (!material?.isMaterial) continue;
    into.materials.add(material);
    if (counted.has(material)) continue;
    counted.add(material);
    addMaterialTextures(material, into);
  }
  if (object.skeleton) into.skeletons.add(object.skeleton);
}

function collectPaintSceneResources(root, into) {
  root?.traverse?.(child => addObjectResources(child, into));
  return into;
}

// 今のペイントの場面（部品の組・元の車体）と、そのペイントの画像。
function currentPaintSceneResources() {
  const found = emptyResourceSets();
  for (const root of variantRoots.values()) collectPaintSceneResources(root, found);
  collectPaintSceneResources(variantSourceModel, found);
  for (const texture of [variantSourcePaintTexture, ...(variantSourceMasks || []), baseDetailNormalTexture,
    ...baseDetailNormalProbeTextures.values(), ...baseDetailMaskProbeTextures.values()]) {
    if (texture?.isTexture) found.textures.add(texture);
  }
  return found;
}

// ページに残す資源：最初の読み込みの前からある物、場面のうち車の部品の組の外にある物（床・接地の影・光）、
// 環境、画面の仕上げ・比較の描画先。
let paintSwapInitialTracked = null;
function trackedResourceSnapshot() {
  return {geometries: new Set(trackedGeometries), materials: new Set(trackedMaterials),
    textures: new Set(trackedTextures), skeletons: new Set(trackedSkeletons)};
}
// 最初の読み込みの直前（ページの初期化が済んだ後）に、差し替えで比べる表示の設定と、残す資源の控えを取る。
function capturePaintSwapBaseline() {
  paintSwapInitialTracked = trackedResourceSnapshot();
  paintSwapInitialViewSettings = paintSwapViewSettings();
}
function persistentPageResources() {
  const found = emptyResourceSets();
  for (const kind of Object.keys(found)) {
    for (const item of paintSwapInitialTracked?.[kind] || []) found[kind].add(item);
  }
  const roots = new Set(variantRoots.values());
  const walk = object => {
    if (roots.has(object)) return;
    addObjectResources(object, found);
    object.children.forEach(walk);
  };
  walk(scene);
  collectPaintSceneResources(presentationCompositeScene, found);
  collectPaintSceneResources(compareCompositeScene, found);
  for (const texture of [scene.environment, scene.background, studioEnvironmentTarget?.texture,
    presentationRenderTarget?.texture, compareRenderTargetA?.texture, compareRenderTargetB?.texture,
    flatDetailNormalTexture]) {
    if (texture?.isTexture) found.textures.add(texture);
  }
  // 灯の光の輪の画像（2026-12-09。光の輪の無い車へ替えても捨てない）
  if (carLampGlowTexture?.isTexture) found.textures.add(carLampGlowTexture);
  // 光り方の画像の部品の平らな法線の見え方（2026-11-29。画像の実体は flatDetailNormal と共有なので捨てない）
  for (const texture of partRmaoFlatNormals.values()) found.textures.add(texture);
  // 同じ車の差し替えで写しを作る元の場面（形・画像・材質。2026-11-20）。
  collectPaintSceneResources(pristineMeshGltf?.gltf?.scene, found);
  // 同じ車の差し替えで持ち越すテクスチャ（覆い・飾りの画像と見え方）。
  for (const item of paintSwapCarriedTextures?.masks || []) {
    if (item?.texture?.isTexture) found.textures.add(item.texture);
  }
  // 段階に分けた表示で、全部そろった場面へ持ち越すペイントの画像（2026-11-22）。
  if (paintSwapCarriedTextures?.paint?.isTexture) found.textures.add(paintSwapCarriedTextures.paint);
  for (const texture of [...sourceBodyTrimTextures.values(), ...sourceBodyTrimTextureViews.values()]) {
    if (texture?.isTexture) found.textures.add(texture);
  }
  // 仕上げの画像とその見え方の覚え（2026-11-29）。覚えに残す画像は捨てない（捨てると、次のペイントが捨てた画像を
  // そのまま使い、中身が 0 になる。法線が 0 だと上塗りの法線が裏返り、外板が黒い鏡のようになった）。
  for (const texture of [...finishTextures.values(), ...finishTextureViews.values(), finishWhiteTexture]) {
    if (texture?.isTexture) found.textures.add(texture);
  }
  // タイヤの線の段のマスク・凹凸の高さの画像（材質の欄でなく uniform で渡すので、場面を歩いても見つからない。2026-11-29）
  for (const texture of [...tireLineMaskTextures.values(), ...tireReliefHeightTextures.values()]) {
    if (texture?.isTexture) found.textures.add(texture);
  }
  return found;
}

const TRACKED_RESOURCE_SETS = () => [['geometries', trackedGeometries], ['materials', trackedMaterials],
  ['textures', trackedTextures], ['skeletons', trackedSkeletons]];

// 差し替えの始めに、前のペイントの資源（ページに残す物の外の、記録している物と場面の物）を記録から外す。
// 予算の確かめ・資源の量の計算を、読み直したときと同じ範囲にするため。捨てるのは最初の 1 枚の後。
function retirePaintResources() {
  const persistent = persistentPageResources();
  const retired = emptyResourceSets();
  retired.untracked = emptyResourceSets();
  for (const [kind, tracked] of TRACKED_RESOURCE_SETS()) {
    for (const item of [...tracked]) {
      if (persistent[kind].has(item)) continue;
      retired[kind].add(item);
      tracked.delete(item);
    }
  }
  const scenePaint = currentPaintSceneResources();
  for (const kind of Object.keys(scenePaint)) {
    for (const item of scenePaint[kind]) {
      if (persistent[kind].has(item) || retired[kind].has(item)) continue;
      retired[kind].add(item);
      retired.untracked[kind].add(item);
    }
  }
  return retired;
}

// 影の段の材質が持ち続ける画像を外す（2026-12-26）。Three.js の影の段は、部品の材質の画像を共用の材質の uniform に
// 入れて描き、次の部品に画像が無くても前の値を残す。車を替えて捨てた画像がここに残ると、次の影の段で閉じた画像
// （大きさ 0）を GPU へ送り直して GL のエラーになり、その次のペイントのエラーの確かめで Viewer が止まっていた。
const shadowStageMaterials = new Set();
THREE.Object3D.prototype.onBeforeShadow = function (_renderer, _object, _camera, _shadowCamera, _geometry, material) {
  if (!material?.isMaterial || shadowStageMaterials.has(material)) return;
  shadowStageMaterials.add(material);
  // 部品ごとに作られた影の段の材質は、その部品の材質と一緒に捨てられる
  material.addEventListener('dispose', () => shadowStageMaterials.delete(material));
};
function forgetShadowStageTextures(released) {
  for (const material of shadowStageMaterials) {
    for (const uniform of Object.values(renderer.properties.get(material)?.uniforms || {})) {
      if (released.has(uniform?.value)) uniform.value = null;
    }
  }
}

// 画像を捨て、画像の元（ImageBitmap）を、残す画像と共有していなければ閉じる。GPU で作ったペイントの画像の WebGL は
// 手放す（読み込みごとに新しく作るので、溜まると Chromium が古い文脈から落とす。一番古いのは Viewer 本体の文脈）。
function releaseTextures(textures, keepTextures) {
  const keptImages = new Set();
  for (const texture of keepTextures) if (texture.image) keptImages.add(texture.image);
  const released = new Set();
  forgetShadowStageTextures(new Set([...textures].filter(texture => !keepTextures.has(texture))));
  for (const texture of textures) {
    if (keepTextures.has(texture)) continue;
    texture.dispose();
    const image = texture.image;
    if (!image || keptImages.has(image) || released.has(image)) continue;
    released.add(image);
    try {
      if (gpuAtlasCanvases.has(image)) {
        gpuAtlasCanvases.delete(image);
        image.getContext('webgl2')?.getExtension('WEBGL_lose_context')?.loseContext();
      } else if (typeof image.close === 'function') {
        image.close();
      }
    } catch (_error) {
      // 手放せなくても、参照が無くなれば解放される。
    }
  }
  return released.size;
}

// 差し替えの始めに、前のペイントの形と画像をすぐ捨てる。新しいペイントはこれらを使わない（使い回す覚えは空にする）
// ので、読み直しと同じく、前のペイントと新しいペイントの GPU のメモリーを同時に持たない。材質は、新しい材質が同じ
// シェーダーを使い始めるまで残す（先に捨てるとシェーダーも捨てられて作り直しになる）。前の 1 枚は画面に残る
// （差し替えの間は描かない）。
function releaseRetiredPaintData(retired) {
  const persistent = persistentPageResources();
  for (const geometry of retired.geometries) if (!persistent.geometries.has(geometry)) geometry.dispose();
  retired.releasedImages = releaseTextures(retired.textures, persistent.textures);
  retired.geometries.clear();
  retired.textures.clear();
}

// 前のペイントの材質のシェーダーを残すための材質（2026-11-20、FH6 に近づける案 ③）。Three.js は、材質を捨てて
// そのシェーダーを使う材質が無くなると、シェーダーも捨てる。同じ車でも、ペイントによってシェーダーの形が違う
// （下地の細部の法線の画像の有無など）ので、行き来するたびにシェーダーを作り直していた（1 回 約 0.25 秒）。
// 捨てる材質のうち、シェーダーの鍵の組ごとに 1 つを、描かずに持っておく（画像への参照は外す）。最近の 48 組まで。
const PROGRAM_KEEPER_LIMIT = 48;
const programKeepers = new Map();

function programKeySet(material) {
  const programs = renderer.properties.get(material)?.programs;
  if (!programs || !programs.size) return '';
  return [...programs.keys()].sort().join('\n');
}

function releaseKeeperTextures(material) {
  for (const [name, value] of Object.entries(material)) {
    if (value?.isTexture) material[name] = null;
  }
  for (const uniform of Object.values(material.userData?.lo4Uniforms || {})) {
    if (uniform?.value?.isTexture) uniform.value = null;
  }
}

// 捨てる代わりにシェーダーの持ち手にしたら true（呼び出し側は捨てない）。
function keepRetiredMaterialProgram(material) {
  const keys = programKeySet(material);
  if (!keys) return false;
  if (programKeepers.has(keys)) {
    const keeper = programKeepers.get(keys);
    programKeepers.delete(keys);
    programKeepers.set(keys, keeper);  // 最近使った順の後ろへ
    return false;
  }
  releaseKeeperTextures(material);
  programKeepers.set(keys, material);
  while (programKeepers.size > PROGRAM_KEEPER_LIMIT) {
    const [oldestKeys, oldest] = programKeepers.entries().next().value;
    programKeepers.delete(oldestKeys);
    oldest.dispose();
  }
  return true;
}

// 前のペイントの材質（と骨）を、新しい場面の最初の 1 枚を描いた後に捨てる（新しい材質がシェーダーを使い始めた後
// なので、同じシェーダーは捨てられない）。新しいペイントでも使っている物は捨てずに記録へ戻す。
function disposeRetiredPaintResources(retired) {
  // 今の場面の資源（返す値の scene。続けて呼ぶ releaseUnusedCarriedTextures が使い回す）に、記録と残す物を足した物を残す
  const scene = currentPaintSceneResources();
  const keep = Object.fromEntries(Object.entries(scene).map(([kind, items]) => [kind, new Set(items)]));
  const persistent = persistentPageResources();
  for (const [kind, tracked] of TRACKED_RESOURCE_SETS()) {
    for (const item of tracked) keep[kind].add(item);
    for (const item of persistent[kind]) keep[kind].add(item);
  }
  let kept = 0;
  for (const [kind, tracked] of TRACKED_RESOURCE_SETS()) {
    for (const item of retired[kind]) {
      if (!keep[kind].has(item)) continue;
      kept += 1;
      if (!retired.untracked[kind].has(item)) tracked.add(item);
    }
  }
  for (const geometry of retired.geometries) if (!keep.geometries.has(geometry)) geometry.dispose();
  let programKeepersAdded = 0;
  for (const material of retired.materials) {
    if (keep.materials.has(material)) continue;
    if (keepRetiredMaterialProgram(material)) programKeepersAdded += 1;
    else material.dispose();
  }
  const released = releaseTextures(retired.textures, keep.textures);
  for (const skeleton of retired.skeletons) if (!keep.skeletons.has(skeleton)) skeleton.dispose?.();
  return {kept, released: (retired.releasedImages || 0) + released, programKeepersAdded,
    programKeepers: programKeepers.size, scene};
}

// 別の車への入れ替え（2026-11-23）：前の車の飾りの画像とその見え方の覚え（名前は中身の SHA。同じ車の差し替えでは
// 持ち越す）を外す。別の車ではほとんど使わず、残すと GPU のメモリーの見積もりに車の数だけ積み上がる（4 台目で
// 予算を超えた）。外した画像は、前の場面の資源と一緒に捨てる（retirePaintResources の後に残らない）。
// 仕上げの画像とその見え方の覚え（finishTextures・finishTextureViews。2026-11-29）も同じく外し、次の車で読み直す。
function dropCarTextureCaches() {
  for (const cache of [sourceBodyTrimTextures, sourceBodyTrimTextureViews, lampTextureViews, bodyTrimAlphaMaskViews,
    finishTextures, finishTextureViews, tireLineMaskTextures, tireReliefHeightTextures]) {
    cache.clear();
  }
}

function reportPaintSwap(payload) {
  try {
    const api = window.pywebview?.api;
    if (api?.report_paint_swap) void Promise.resolve(api.report_paint_swap(payload)).catch(() => false);
  } catch (_error) {
    // Python へ届かなくても、差し替えそのものは続ける（Python は時間切れで読み直す）。
  }
}

async function swapPaint(nextUrl) {
  const reject = reason => {
    reportPaintSwap({accepted: false, reason});
    return {accepted: false, reason};
  };
  if (paintSwapInProgress) return reject('swap-in-progress');
  if (viewerDisposed || !modelReady || !firstFrameReady) return reject('viewer-not-ready');
  // 段階に分けた表示で、残りを足す前・足している間は受け付けない（Python がページを読み直す）
  if (progressivePending()) return reject('progressive-pending');
  if (stockOnlyGpuSession || wheelTireInspectionScope || partOptionSwitching || rmCaptureBusy || rmCaptureFormat) {
    return reject('special-view');
  }
  if (effectiveCompareMode() !== 'off' || demoMosaicBody?.checked || atlasPngProbeRequested) return reject('special-view');
  if (paintSwapViewSettings() !== paintSwapInitialViewSettings) return reject('view-settings');
  let target;
  try {
    target = new URL(String(nextUrl), window.location.href);
  } catch (_error) {
    return reject('invalid-url');
  }
  if (target.origin !== window.location.origin || target.pathname !== window.location.pathname) {
    return reject('other-server');
  }
  const current = new URLSearchParams(window.location.search);
  for (const key of new Set([...current.keys(), ...target.searchParams.keys()])) {
    if (PAINT_SWAP_VARIABLE_PARAMS.has(key)) continue;
    if (JSON.stringify(current.getAll(key)) !== JSON.stringify(target.searchParams.getAll(key))) {
      return reject('parameter:' + key);
    }
  }
  let manifest;
  try {
    const response = await fetch('./api/manifest', {cache: 'no-store', signal: loadAbort.signal});
    if (!response.ok) return reject('manifest-http-' + response.status);
    manifest = await response.json();
  } catch (_error) {
    return reject('manifest-unavailable');
  }
  if (manifest?.inspection_runtime?.stock_body_only?.enabled === true) return reject('stock-body');
  // 同じ車か（目録の車体の GLB の識別が、今描いている GLB と同じ。2026-11-23）。同じなら受け取った GLB とその解析を使い回す。
  // 違えば（別の車。途中の段 paint は GLB がまだ無い）、GLB を読み直して場面を入れ替える。
  const nextMeshId = String(manifest?.inspection_runtime?.local_mesh_id || '');
  const nextProgressive = manifest?.inspection_runtime?.progressive || {};
  const sameMesh = Boolean(nextMeshId) && nextMeshId === currentLocalMeshId
    && lastMeshBuffer instanceof ArrayBuffer && lastMeshBuffer.byteLength > 0;
  // 別の車を段に分けて受け取るなら、全部そろうまで前の車の最後の 1 枚を止まった絵として重ねる（2026-11-28）。
  // 前の車の場面と画像を外す前に写す
  if (!sameMesh && ['paint', 'first', 'parts'].includes(String(nextProgressive.stage || ''))) {
    captureProgressiveFreezeFrame();
  }
  // 同じ車（同じ車体の GLB か、同じ車の番号）の差し替えでは、視点（位置・向き・寄り）と車体のひっくり返しを持ち越す
  // （2026-12-09。ペイント無しの欄で色・リム等を替えるたびに初めの位置へ戻っていた）。運転席の視点は、読み込みの後の
  // refreshDriverViewAfterModelChange が同じ向きで置き直す。自動回転・開け閉めは差し替えで変えない
  const nextCarId = Number(manifest?.livery?.target_car_id) || 0;
  const sameCar = sameMesh || (nextCarId > 0 && nextCarId === currentCarId());
  const keptCameraPose = sameCar ? {
    position: camera.position.clone(), quaternion: camera.quaternion.clone(), up: camera.up.clone(),
    target: controls.target.clone(),
  } : null;
  // 前に残した読み直しの控えは捨てる（差し替えに失敗して読み直すときは、下で今の視点を残し直す）
  try {
    window.sessionStorage.removeItem('lo4fh6-viewer-reload-state-v1');
  } catch (_error) {
    // sessionStorage が使えなくても差し替えは続ける
  }
  paintSwapInProgress = true;
  slideshowControls.moved();
  carSwapInProgress = !sameMesh;
  reportPaintSwap({accepted: true, same_mesh: sameMesh});
  if (!sameMesh) {
    // 別の車：前の車の GLB の解析（写しの元）と受け取ったデータは使わない。先に外して、形と画像を前の場面と一緒に捨てる
    pristineMeshGltf = null;
    lastMeshBuffer = null;
    currentLocalMeshId = '';
    dropCarTextureCaches();
    // 車体のひっくり返しは、別の車では元の向きに戻す（開き直したときと同じ。2026-12-07）
    if (!sameCar) {
      vehicleFlipped = false;
      if (flipVehicleCheckbox) flipVehicleCheckbox.checked = false;
    }
  }
  // 車ごとに同じテクスチャ（覆い・飾りの画像と見え方）は持ち越す（読み込みと GPU への送りを省く。2026-11-20）。
  // 別の車でも、覆いは中身（SHA）が同じ物だけ使い回し、違う物は最初の 1 枚の後に捨てる。
  paintSwapCarriedTextures = carryPaintSwapTextures();
  // 前のペイントの場面を外す（最後の 1 枚は画面に残る。資源は記録から外し、新しい場面の最初の 1 枚の後に捨てる）。
  const retired = retirePaintResources();
  for (const root of variantRoots.values()) scene.remove(root);
  releaseRetiredPaintData(retired);
  paintSwapRetired = retired;
  // URL と、URL から読む設定を新しいペイントにする（違ってよいのは部品の選択だけ）。
  window.history.replaceState(window.history.state, '', target.href);
  for (const key of [...viewerParams.keys()]) viewerParams.delete(key);
  for (const [key, value] of target.searchParams) viewerParams.append(key, value);
  requestedPartSelection = parseRequestedPartSelection();
  requestedBodyKitPartId = Number(viewerParams.get('body-kit'));
  requestedPartOptions = parsePartOptionsParam(viewerParams.get('parts'));
  // 読み込みのたびに作り直す状態を、ページを読み込んだときと同じにする。
  modelReady = false;
  firstFrameReady = false;
  firstViewReported = false;
  gpuOnlyPaintCompleted = false;
  sourceMeshFinishVerifiedGroups = null;
  receivedWheelGlbAudit = null;
  sourceWheelMaterialAudit.glb = 0;
  sourceWheelMaterialAudit.declared = null;
  sourceWheelMaterialAudit.variants = new Map();
  sourceWheelMaterialAudit.delivered = false;
  inspectionWheels = null;
  pendingCameraViewFrame = null;
  // 部品の重ねの読み込み済みの印と、部品の組ごとの数（どちらも前の車の場面のもの）。
  loadedPartOptionKeys.clear();
  variantCounts = new Map();
  // 車体の飾りの画像と見え方の覚えは持ち越す（画像の名前は中身の SHA、見え方の鍵は画像・UV・繰り返し・色合い。
  // 同じ車なので次のペイントも同じものを使う。読めなかった画像は読み直す）。
  sourceBodyTrimTextureFailures = 0;
  viewerDisplayReportSaved = false;
  model = null;
  for (const key of Object.keys(timings)) delete timings[key];
  startedAt = performance.now();
  latestViewerStage = 'script_loaded';
  if (renderErrorWarning) {
    renderErrorWarning.textContent = '';
    renderErrorWarning.classList.add('hidden');
  }
  if (sameMesh) {
    viewerEvent('paint-swap-started', '', {meshBytes: lastMeshBuffer.byteLength});
    paintSwapPreloaded = {manifest, meshBuffer: lastMeshBuffer, cameraPose: keptCameraPose};
  } else {
    // 別の車：目録だけ持ち越し、GLB はサーバーから読む。途中の段（paint）なら、ペイントの画像を先に作って車体の形を待つ
    viewerEvent('car-swap-started', '', {progressiveStage: String(nextProgressive.stage || 'complete')});
    // 車体の GLB は、目録を受け取ったらすぐ別の糸で頼む（2026-11-28 の 3 回目。以前は部品の画像の束・ペイントの
    // 入力の後に頼んでいたので、ブラウザーの同時接続（6 本）が空くまで 0.1〜0.2 秒待っていた）。受け取った GLB は、
    // 応答の識別が目録の local_mesh_id と同じときだけ使う（違えば今までどおり頼み直す）。途中の段（paint）は GLB が無い。
    const earlyMesh = nextProgressive.stage !== 'paint' && manifest?.inspection_runtime?.local_mesh === true
      ? fetchSwapMeshInWorker('./api/local-mesh') : null;
    paintSwapPreloaded = {manifest, carSwap: true, early: earlyMesh ? {mesh: earlyMesh} : null,
      cameraPose: keptCameraPose};
  }
  // 同じ車の差し替えを読み直しで終えるときは、持ち越す視点を読み直しの控えに残す
  const reloadKeepingView = () => {
    if (keptCameraPose) {
      camera.position.copy(keptCameraPose.position);
      controls.target.copy(keptCameraPose.target);
      saveViewerReloadState();
    }
    window.location.replace(target.href);
  };
  // 最初の 1 枚が読み込みの時間切れまでに描けなければ、新しい URL でページを読み直す（最初の読み込みと同じ安全策）。
  window.clearTimeout(paintSwapTimer);
  paintSwapTimer = window.setTimeout(() => {
    if (paintSwapInProgress) reloadKeepingView();
  }, viewerLoadTimeoutMs);
  try {
    await loadPackage();
  } catch (error) {
    console.error(error);
  }
  if (!modelReady) {
    // 作り直しに失敗した。新しい URL でページを読み直す（読み直したときと同じ結果にする。失敗が続けば
    // 読み直しの側で従来どおりエラーを出す）。
    window.clearTimeout(paintSwapTimer);
    paintSwapInProgress = false;
    carSwapInProgress = false;
    reloadKeepingView();
    return {accepted: true, reloaded: true};
  }
  return {accepted: true};
}
window.lo4fh6SwapPaint = swapPaint;
// 差し替えの準備の間、前のペイントの上に状態を出す（Python の準備の進み具合。最初の 1 枚を描くと消える）。
// ブリッジが送る状態の文（2026-11-29）。{key, text, en} の形なら、識別子（key）から今の言語の文を選ぶ（日本語は text）。
// 以前の形（文だけ）もそのまま出す。
function bridgeStatusText(message) {
  const text = String((message && typeof message === 'object' ? message.text : message) || '');
  if (!message || typeof message !== 'object') message = {text};
  if (getLanguage() === 'ja') return text;
  if (message.key && hasTranslation(message.key)) return t(message.key);
  if (!/[\u3040-\u30ff\u3400-\u9fff]/.test(text)) return text;
  return t('bridge.status.preparing');
}
window.lo4fh6ShowPaintSwapStatus = message => setStatus(bridgeStatusText(message));

// ページの最初の読み込みで、index.html が viewer.js・Three.js の読み込みと並べて先に頼んだ目録と車体の GLB
// （2026-11-28）。最初の loadPackage だけが 1 回使う。GLB は、受け取った物の識別（応答の X-LO4FH6-Mesh-Id）が
// 目録の local_mesh_id と同じときだけ使い、違えば（段階に分けた表示で段が進んだ等）今までどおり頼み直す。
let earlyPageFetch = window.__lo4fh6EarlyFetch || null;
window.__lo4fh6EarlyFetch = null;
function takeEarlyPageFetch() {
  const early = earlyPageFetch;
  earlyPageFetch = null;
  return early;
}
async function earlyMeshBuffer(early, meshId) {
  const received = early ? await early.mesh : null;
  if (!received?.ok || !meshId || received.id !== meshId || !(received.buffer instanceof ArrayBuffer)) return null;
  // 受け取った糸（index.html）で求めた SHA-256 を、このデータの覚えに入れる（2026-11-30。ページの糸で求め直さない）
  if (/^[0-9a-f]{64}$/.test(String(received.sha256 || '')) && !meshBufferFacts.has(received.buffer)) {
    meshBufferFacts.set(received.buffer, {byteLength: received.buffer.byteLength,
      values: new Map([['sha256', Promise.resolve(received.sha256)]])});
  }
  return received.buffer;
}

// 入れ替えの車体の GLB を受け取る別の糸（2026-11-28 の 3 回目）。最初の 1 枚の後に立てておき、入れ替えのたびに使う
// （頼むたびに糸を立てると、立ち上がるまで頼むのが 0.05〜0.1 秒遅れた）。受け取ったデータの SHA-256 もその糸で
// 求め、ページの糸では求め直さない（約 20 ms。原本の材質の検証で使う値は、同じバイト列から求めた同じ値）。
// 返す形は index.html の __lo4fh6FetchBufferInWorker と同じ（{ok, status, id, buffer}。受け取れなければ null）。
const SWAP_MESH_WORKER_SOURCE = "onmessage = async event => { const {serial, url} = event.data || {};"
  + " try { const response = await fetch(url); const id = response.headers.get('X-LO4FH6-Mesh-Id') || '';"
  + " if (!response.ok) { postMessage({serial, ok: false, status: response.status, id}); return; }"
  + " const buffer = await response.arrayBuffer(); let sha256 = '';"
  + " try { sha256 = [...new Uint8Array(await crypto.subtle.digest('SHA-256', buffer))]"
  + ".map(n => n.toString(16).padStart(2, '0')).join(''); } catch (_) { sha256 = ''; }"
  + " postMessage({serial, ok: true, status: response.status, id, buffer, sha256}, [buffer]);"
  + " } catch (_) { postMessage({serial, failed: true}); } };";
let swapMeshWorker = null;
let swapMeshSerial = 0;
const swapMeshWaiting = new Map();
function swapMeshWorkerInstance() {
  if (swapMeshWorker) return swapMeshWorker;
  const source = URL.createObjectURL(new Blob([SWAP_MESH_WORKER_SOURCE], {type: 'text/javascript'}));
  const worker = new Worker(source);
  worker.onmessage = event => {
    const data = event.data || {};
    const resolve = swapMeshWaiting.get(data.serial);
    if (!resolve) return;
    swapMeshWaiting.delete(data.serial);
    if (data.failed) { resolve(null); return; }
    if (data.ok && data.buffer instanceof ArrayBuffer && /^[0-9a-f]{64}$/.test(String(data.sha256 || ''))) {
      // 求めた SHA-256 を、このデータの覚えに入れる（meshBufferSha256 が使う）
      meshBufferFacts.set(data.buffer, {byteLength: data.buffer.byteLength,
        values: new Map([['sha256', Promise.resolve(data.sha256)]])});
    }
    resolve({ok: data.ok === true, status: data.status, id: data.id || '', buffer: data.buffer});
  };
  // 糸が使えなくなった：待っている物は受け取れなかったことにし（呼んだ側が今までどおり頼み直す）、次は立て直す
  worker.onerror = event => {
    event?.preventDefault?.();
    if (swapMeshWorker === worker) swapMeshWorker = null;
    worker.terminate();
    URL.revokeObjectURL(source);
    for (const resolve of swapMeshWaiting.values()) resolve(null);
    swapMeshWaiting.clear();
  };
  swapMeshWorker = worker;
  return worker;
}
function fetchSwapMeshInWorker(url) {
  try {
    const worker = swapMeshWorkerInstance();
    const serial = ++swapMeshSerial;
    return new Promise(resolve => {
      swapMeshWaiting.set(serial, resolve);
      worker.postMessage({serial, url: new URL(url, window.location.href).href});
    });
  } catch (_error) {
    return typeof window.__lo4fh6FetchBufferInWorker === 'function'
      ? window.__lo4fh6FetchBufferInWorker(url) : Promise.resolve(null);
  }
}

// 車体の GLB を受け取る。別の糸（index.html の Worker）で受け取れれば、そちらで受け取る（ページの糸が忙しくても進む）。
async function fetchLocalMeshBuffer(signal) {
  // 立ててある糸（入れ替えの糸。初めて開く車の段を待つ間にも立てておく）があれば、それで受け取る（糸を立てる待ちが
  // 無く、SHA-256 もその糸で求める。2026-11-30。以前は段ごとに糸を立て、受け取りが 0.05〜0.07 秒遅れていた）
  const offThread = swapMeshWorker ? fetchSwapMeshInWorker : window.__lo4fh6FetchBufferInWorker;
  if (typeof offThread === 'function') {
    const received = await offThread('./api/local-mesh');
    if (signal?.aborted) throw new DOMException('Aborted', 'AbortError');
    if (received?.ok && received.buffer instanceof ArrayBuffer) return received.buffer;
    if (received && received.ok === false) throw new Error(`Car mesh load failed (${received.status}).`);
  }
  const response = await fetch('./api/local-mesh', {signal});
  if (!response.ok) throw new Error(`Car mesh load failed (${response.status}).`);
  return response.arrayBuffer();
}

async function loadPackage() {
  // 差し替え（swapPaint）では、読み済みの目録と同じ車体の GLB のデータを使う。
  const preloaded = paintSwapPreloaded;
  paintSwapPreloaded = null;
  // 別の車への入れ替えでは、swapPaint が目録の直後に頼んだ GLB（early.mesh）を使う
  const early = preloaded ? (preloaded.early || null) : takeEarlyPageFetch();
  // 段階に分けた表示の次の段を、今の場面を描いたまま足す（2026-11-23）。新しい部品の組は場面の外で作り、
  // シェーダーと画像を少しずつ作ってから入れ替える（stagedProgressiveCommit）。失敗は呼び出し側へ返す。
  const staged = preloaded?.staged === true;
  // 1 段目の温めを打ち切り、隠した 1 枚を描かずに次の段へ進むか（2026-12-01）
  let skipFirstFrame = false;
  try {
    phase('manifest', t('phase.manifest'));
    let manifest;
    if (preloaded?.manifest) {
      manifest = preloaded.manifest;
    } else {
      const response = (early ? await early.manifest : null)
        || await fetch('./api/manifest', { cache: 'no-store', signal: loadAbort.signal });
      reportViewerStage('manifest_http', 'http_status=' + response.status);
      if (!response.ok) throw new Error(await response.text());
      manifest = await response.json();
    }
    reportViewerStage('manifest_parsed');
    currentManifest = manifest;
    // 準備の前に開いたページ（URL に部品の選択が無い）は、目録の部品の選択を使う（2026-11-28。部品の選択は準備で決まる）
    const manifestPartSelection = manifest?.inspection_runtime?.requested_part_selection;
    if (!viewerParams.has('part-selection') && manifestPartSelection && typeof manifestPartSelection === 'object'
        && Object.keys(manifestPartSelection).length) {
      requestedPartSelection = new Map(Object.entries(manifestPartSelection)
        .map(([partType, value]) => [String(partType), Number(value)])
        .filter(([partType, value]) => partType && Number.isInteger(value)));
    }
    applyAutoRotateSpeed(manifest?.viewer_preferences?.auto_rotate_speed);
    // 研究・診断用の欄の入・切は最初の 1 回だけ受け取る（段階の表示の次の段・部品の選択などで目録を読み直したときに、
    // 頁で変えた入・切を戻さない）
    if (!researchMenuPreferenceApplied) {
      researchMenuPreferenceApplied = true;
      applyResearchMenuVisibility(manifest?.viewer_preferences?.show_research_menu === true);
    }
    if (!lampLightsPreferenceApplied) {
      lampLightsPreferenceApplied = true;
      applyLampLights(manifest?.viewer_preferences?.lights !== false);
    }
    if (!sceneLightingPreferenceApplied) {
      sceneLightingPreferenceApplied = true;
      if (!viewerParams.has('environment')) applySavedSceneLighting(manifest?.viewer_preferences?.lighting);
    }
    if (!displayPreferencesApplied) {
      displayPreferencesApplied = true;
      applyViewerDisplayPreferences(manifest?.viewer_preferences);
      // 保存した設定で開いた状態を、同じ窓での入れ替えで比べる元にする（読み直しても同じ設定で開くため。照明・
      // 自動回転を保存した値にしたら、毎回入れ替えを断って読み直していた）
      if (paintSwapInitialViewSettings !== null) paintSwapInitialViewSettings = paintSwapViewSettings();
    }
    updateDemoTitle();
    updateVehicleInfo();
    plainPaintMenu.update(manifest);
    openOrderControls.update(manifest);
    slideshowControls.update();
    const runtime = manifest.inspection_runtime || {};
    renderContract = runtime.render_contract || {};
    // 段階に分けた表示（2026-11-22）：first なら、ホイール・タイヤ・ブレーキと部品の色は後から足す
    const progressive = runtime.progressive || {};
    progressiveStage = ['first', 'parts'].includes(progressive.stage) ? progressive.stage : 'complete';
    currentLocalMeshId = String(runtime.local_mesh_id || '');
    // 持ち越したペイントの画像は、同じ目録（区画の領域と GPU の配置）から作った物だけを使う
    const carriedPaintTexture = preloaded?.paintTexture?.isTexture
      && (!preloaded.paintSignature || preloaded.paintSignature === paintAtlasSignature(renderContract))
      ? preloaded.paintTexture : null;
    progressiveGeneration = Number.isSafeInteger(Number(progressive.generation)) ? Number(progressive.generation) : 0;
    // 第 0 段（ページを開いたとき、または開いているページへ別の車を入れ替えるとき。2026-11-23）
    if (progressive.stage === 'paint' && (!preloaded || preloaded.carSwap === true)) {
      progressiveStage = 'paint';
      await preparePaintStage(runtime);
      return;
    }
    if (runtime.stock_body_only?.enabled === true) {
      await loadVerifiedStockBody(runtime);
      return;
    }
    bodyKitVariantCatalog = Array.isArray(runtime.body_kit_variants)
      ? runtime.body_kit_variants.filter(item => Number.isInteger(Number(item?.body_kit_part_id)))
      : [];
    // その場でキットを替えるときに使う（2026-12-08）。読み込みのたびに、前の場面の重ね合わせは忘れる
    bodyKitPartOptionsRuntime = runtime.part_options;
    loadedBodyKitOverlays.clear();
    const legacyBodyKitOverlay = runtime.body_kit_overlay || {};
    const requestedVariant = Number.isInteger(requestedBodyKitPartId)
      ? bodyKitVariantCatalog.find(item => Number(item.body_kit_part_id) === requestedBodyKitPartId) || null
      : null;
    const legacyPartId = Number(legacyBodyKitOverlay?.body_kit_part_id);
    const legacyVariant = Number.isInteger(legacyPartId)
      ? bodyKitVariantCatalog.find(item => Number(item.body_kit_part_id) === legacyPartId) || null
      : null;
    // 利用者がキットを選んでいなければ、題名に書かれたキットを選ぶ（準備した車体が標準のときだけ。2026-12-03）
    const titleVariant = !viewerParams.has('body-kit') && (!legacyVariant || legacyVariant.variant_hint === 'stock')
      ? bodyKitForTitle(manifest?.livery?.title, bodyKitVariantCatalog, item => bodyKitWheelSpread(item, renderContract)) : null;
    if (titleVariant) viewerEvent('body-kit-from-title', String(titleVariant.body_kit_part_id));
    const bodyKitOverlay = requestedVariant || titleVariant || legacyVariant || bodyKitVariantCatalog[0] || legacyBodyKitOverlay;
    activeBodyKitPartId = Number.isInteger(Number(bodyKitOverlay?.body_kit_part_id))
      ? Number(bodyKitOverlay.body_kit_part_id)
      : null;
    // 選んだボディキット（URL の body-kit が一覧にあったとき。引き継ぐ元として Python へ知らせる）
    bodyKitExplicitlySelected = requestedVariant !== null;
    updateBodyKitControl();
    updateAssemblyInfo();
    const bodyKitRemovedEntries = Array.isArray(bodyKitOverlay.removed_entries) ? bodyKitOverlay.removed_entries : [];
    // 選んだボディキットの部品の一覧（ボディキットごとの一覧があれば、それを使う。2026-11-30。以前は準備した
    // 標準の車体の一覧のままだった）。前に選んでいた部品が新しい一覧に無ければ、下で標準に戻す
    partOptionCatalog = partOptionCatalogForBodyKit(runtime.part_options, activeBodyKitPartId);
    activePartOptions = new Map([...requestedPartOptions].filter(([family, id]) => partOptionCatalog.some(
      entry => entry.family === family && entry.options.some(option => option.id === id && !option.is_stock))));
    // 引き継いだ選択のうち、この車の一覧に無い物は既定に戻した。URL もそれに合わせる（2026-11-30）
    syncBodyPartsUrl(requestedVariant !== null);
    bodyPartsCatalogReady = true;
    updatePartOptionControls();
    updateWheelSizeControls();
    updateRenderInfo();
    updateFinishInfo();
    if (
      !runtime.local_mesh
      || renderContract.format !== RENDER_CONTRACT_FORMAT
    ) {
      throw new Error(
        'The Viewer has not prepared this car\'s exact local FH6 livery mesh and section masks yet. '
        + 'Choose the FH6 Content folder and reopen the package.'
      );
    }
    const availableFilters = new Set(renderContract.filters || []);
    if (sectionFilterSelect) {
      for (const option of sectionFilterSelect.options) {
        option.disabled = !availableFilters.has(option.value);
      }
    }

    phase('assets', t('phase.assets'));
    const productionDetailNormal = renderContract?.base_paint_material?.detail_normal || {};
    const probeDetailNormal = renderContract?.base_paint_material?.detail_normal_probe || {};
    const detailMaskProbe = renderContract?.base_paint_material?.detail_mask_probe || {};
    const detailNormalEndpoint = productionDetailNormal?.local_render_endpoint || probeDetailNormal?.local_render_endpoint;
    const detailMaskEndpoint = detailMaskProbe?.local_render_endpoint;
    // 段階に分けた表示の次の段で、下地の細部の画像が前の段と同じなら、読み直さずに今の画像を使う（2026-11-23）
    const reuseDetailTextures = staged && loadedDetailTextureKey === JSON.stringify([
      detailNormalEndpoint || '', detailMaskEndpoint || '', productionDetailNormal, probeDetailNormal, detailMaskProbe]);
    const assetsStart = performance.now();
    // ペイントの画像（GPU で作る）は GLB・部品の画像を待たずに作り始める（2026-11-28。以前は GLB の解析の後に
    // 作っていた。作る中身は同じ）。失敗は GLB の読み込みの後に返す。
    let paintAtlasTexture = null;
    const paintAtlasBuild = carriedPaintTexture ? null : buildPaintAtlasTexture(runtime).then(texture => {
      paintAtlasTexture = texture;
      return texture;
    });
    paintAtlasBuild?.catch(() => {});
    const bodyTrimTexturePreload = preloadSourceBodyTrimTextures();
    const loadResults = await Promise.all([
      Promise.resolve((() => {
        // GPU同士のShaderプリウォーム用: 1px透明テクスチャでCPUペイントではない。
        const placeholder = trackTexture(new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1));
        placeholder.colorSpace = THREE.SRGBColorSpace;
        placeholder.needsUpdate = true;
        return placeholder;
      })()),
      paintSwapMaskTexture(0, Boolean(preloaded)),
      paintSwapMaskTexture(1, Boolean(preloaded)),
      paintSwapMaskTexture(2, Boolean(preloaded)),
      detailNormalEndpoint && !reuseDetailTextures ? loadTexture(`./${detailNormalEndpoint}`) : Promise.resolve(null),
      detailMaskEndpoint && !reuseDetailTextures ? loadTexture(`./${detailMaskEndpoint}`) : Promise.resolve(null),
      (preloaded?.meshBuffer ? Promise.resolve(preloaded.meshBuffer)
        : earlyMeshBuffer(early, currentLocalMeshId).catch(() => null).then(buffer => buffer
          || fetchLocalMeshBuffer(loadAbort.signal))).then(buffer => {
        // 同じ車の次のペイントへの差し替えで使い回す（GLTFLoader は受け取ったデータを変えない）。
        lastMeshBuffer = buffer;
        reportViewerStage('mesh_received');
        if (viewerDisposed) throw new Error('Viewer closed.');
        // ローカルmeshのHTTP応答そのものを調査。生成側のJSON証拠だけを信用しない。
        // 段階に分けた表示の途中の段は、ホイールを外して描くので調べない（全部そろった GLB で調べる）。
        if (wheelSource === 'source-verified' && sourceNeutralResearch && !progressivePartsDeferred()) {
          // 調べの結果は凍った物（Object.freeze）なので、同じデータでは同じ物を使い回す。
          receivedWheelGlbAudit = meshBufferFact(buffer, 'wheelAudit', () => inspectReceivedSourceWheelGlb(buffer));
          window.__lo4fh6ReceivedWheelGlbAudit = receivedWheelGlbAudit;
          viewerEvent('source-wheel-received-glb', '', receivedWheelGlbAudit);
        }
        const proof = renderContract?.source_paint_binding_diagnostics;
        if (proof?.carpaint_binding_complete_for_research === true) {
          if (!globalThis.crypto?.subtle) throw new Error('原本CarPaintのSHA-256検証APIがありません');
          // SHA-256 を求めるのと GLB の解析を並べる（2026-11-28 の 2 回目。以前は SHA-256 を求め終わってから解析を
          // 始めていた）。検証の結果は、材質を作る前（この後の Promise.all の後）にそろう。検証に失敗すれば今までどおり
          // 読み込みを失敗にする（解析の結果は使わない）。
          const parsing = parsedMeshGltf(buffer, staged ? preloaded.reuseGeometryFrom : null);
          parsing.catch(() => {});
          return meshBufferSha256(buffer).then(sha => {
            sourceMeshFinishVerifiedGroups = validateSourceMeshFinishEvidence(proof, sha);
            viewerEvent('source-mesh-finish-standard-signed', '', {
              sourceGlbSha256:sha, materialGroups:sourceMeshFinishVerifiedGroups.size,
              appliedSourceColorSlot:'primary', nativeTwoColorShaderApplied:false,
              xboxApproved:false,
            });
            return parsing;
          });
        }
        if (proof || renderContract?.source_paint_binding_diagnostics_unavailable) {
          viewerEvent('source-mesh-finish-standard-incomplete', '', {
            reason:renderContract.source_paint_binding_diagnostics_unavailable
              || '元Carbin/YRVLの材質Hashが未完備',
            visibleFallbackIsUnverified:true,
          });
        }
        return parsedMeshGltf(buffer, staged ? preloaded.reuseGeometryFrom : null);
      }).then(item => {
        reportViewerStage('mesh_parsed');
        const removedCount = removeBodyKitReplacedMeshes(item.scene, bodyKitRemovedEntries);
        if (removedCount) viewerEvent('body-kit-baseline-removed', String(removedCount), { removed_entries: bodyKitRemovedEntries });
        if (progressivePartsDeferred()) {
          viewerEvent('progressive-first-stage', progressiveStage, {deferredMeshes: removeProgressivePendingParts(item.scene),
            deferredPartTypes: [...PROGRESSIVE_PENDING_PART_TYPES], generation: progressiveGeneration});
        }
        trackObjectResources(item.scene);
        // 部品の陰の画像をまとめ、uv2 を写す（失敗しても陰を付けずに描く。2026-11-29）
        return preparePartAo(item.scene).catch(error => {
          if (viewerDisposed) throw error;
          console.warn('部品の陰の画像を作れませんでした。', error);
          partAoStats.failed += 1;
        }).then(() => item);
      }),
      loadBodyKitOverlay(bodyKitOverlay, loadAbort.signal),
      loadPartOptionOverlays(activePartOptions, loadAbort.signal),
    ]);
    await bodyTrimTexturePreload;
    // 部品の選択肢の重ね合わせの部品の色を契約へ加え、そのTextureも先に読む（読み済みは読み直さない）。
    mergePartOptionBodyTrim(loadResults[loadResults.length - 1]);
    mergePartOptionBodyTrim([{meta: loadResults[loadResults.length - 2]?.bodyKitMeta}]);
    await preloadSourceBodyTrimTextures();
    reportViewerStage('assets_ready');
    if (viewerDisposed) return;
    timings.assetLoadMs = Math.round(performance.now() - assetsStart);
    if (!staged) {
      // 段階に分けた表示の次の段は、今の場面の資源がまだ記録にあるので、入れ替えるときに新しい場面の分で数える。
      // 先に作り終えたペイントの画像は、以前と同じく数えない（以前はこの後に作っていた）。
      const earlyAtlas = paintAtlasTexture && trackedTextures.delete(paintAtlasTexture) ? paintAtlasTexture : null;
      try {
        const assetBytes = resourceBytes();
        modelResourceBytes = assetBytes.geometry + assetBytes.textures;
        resize();
        noteGpuBudget();
      } finally {
        if (earlyAtlas) trackedTextures.add(earlyAtlas);
      }
    }
    phase('materials', t('phase.materials'));
    const [gpuPaintSeedTexture, mask0, mask1, mask2, detailNormal, detailMask, gltf, bodyKitGltf, partOptionOverlays] = loadResults;
    let paintTexture = gpuPaintSeedTexture;
    // 標準のWebGL2 GPUペイントを完成させてから実マテリアルへ接続する。
    // 段階に分けた表示で全部そろった場面へ作り直すときは、第 1 段で作ったペイントの画像をそのまま使う（ペイントは同じ）。
    if (carriedPaintTexture) {
      paintTexture = carriedPaintTexture;
      gpuOnlyPaintCompleted = true;
    } else {
      paintTexture = await paintAtlasBuild;
    }
    if (!reuseDetailTextures) {
      baseDetailNormalTexture = null;
      baseDetailNormalProbeTextures = new Map();
      baseDetailMaskProbeTextures = new Map();
      if (detailNormal) {
        const candidate = basePaintViewerCandidate();
        const configureDetailTexture = (texture, detail, channelOverride = null) => {
          texture.wrapS = THREE.RepeatWrapping;
          texture.wrapT = THREE.RepeatWrapping;
          texture.repeat.set(
            Number.isFinite(Number(detail.u_tiling)) ? Number(detail.u_tiling)
              : (Number.isFinite(Number(candidate.detail_normal_u_tiling)) ? Number(candidate.detail_normal_u_tiling) : 4.0),
            Number.isFinite(Number(detail.v_tiling)) ? Number(detail.v_tiling)
              : (Number.isFinite(Number(candidate.detail_normal_v_tiling)) ? Number(candidate.detail_normal_v_tiling) : 10.0)
          );
          const resolvedChannel = Number.isInteger(Number(channelOverride))
            ? Number(channelOverride)
            : (Number.isInteger(Number(detail.three_uv_channel))
              ? Number(detail.three_uv_channel)
              : (Number.isInteger(Number(candidate.detail_normal_three_uv_channel))
                ? Number(candidate.detail_normal_three_uv_channel) : 1));
          texture.channel = resolvedChannel;
          texture.anisotropy = qualityProfile().anisotropy;
          texture.needsUpdate = true;
          return texture;
        };
        if (productionDetailNormal?.available) {
          baseDetailNormalTexture = configureDetailTexture(detailNormal, productionDetailNormal);
        }
        if (probeDetailNormal?.available) {
          const candidates = Array.isArray(probeDetailNormal.uv_candidates)
            ? probeDetailNormal.uv_candidates.map(Number).filter(Number.isInteger)
            : [0, 1];
          for (const channel of candidates) {
            if (channel !== 0 && channel !== 1) continue;
            const probeTexture = trackTexture(detailNormal.clone());
            configureDetailTexture(probeTexture, probeDetailNormal, channel);
            baseDetailNormalProbeTextures.set(channel, probeTexture);
          }
        }
      }
      if (detailMask && detailMaskProbe?.available) {
        const configureMaskTexture = (texture, channel) => {
          texture.wrapS = THREE.RepeatWrapping;
          texture.wrapT = THREE.RepeatWrapping;
          texture.repeat.set(
            Number.isFinite(Number(detailMaskProbe.u_tiling)) ? Number(detailMaskProbe.u_tiling) : 32.0,
            Number.isFinite(Number(detailMaskProbe.v_tiling)) ? Number(detailMaskProbe.v_tiling) : 32.0
          );
          texture.channel = channel;
          texture.colorSpace = THREE.NoColorSpace;
          texture.anisotropy = qualityProfile().anisotropy;
          texture.needsUpdate = true;
          return texture;
        };
        const candidates = Array.isArray(detailMaskProbe.uv_candidates)
          ? detailMaskProbe.uv_candidates.map(Number).filter(Number.isInteger) : [0, 1];
        for (const channel of candidates) {
          if (channel !== 0 && channel !== 1) continue;
          const probeTexture = trackTexture(detailMask.clone());
          configureMaskTexture(probeTexture, channel);
          baseDetailMaskProbeTextures.set(channel, probeTexture);
        }
        // 地の塗装のカーボンの糸の向きのマスク（carbonWeaveAnisotropyForPaint。2026-12-07）：原本の材質が WeaveMask_Texture に
        // 割り当てた画像を、Python が求めた UV（weave_uv_channel）・繰り返し（weave_repeat）で使う。入れ替えで残す一覧には、
        // この表ごと入る（currentPaintSceneResources）。
        const weaveRepeat = Array.isArray(detailMaskProbe.weave_repeat) ? detailMaskProbe.weave_repeat.map(Number) : [];
        if (detailMaskProbe.semantic_resolution === 'audited_weave_mask_binding'
            && [0, 1].includes(Number(detailMaskProbe.weave_uv_channel))
            && weaveRepeat.length >= 2 && weaveRepeat.every(value => value > 0)) {
          const weaveTexture = configureMaskTexture(trackTexture(detailMask.clone()), Number(detailMaskProbe.weave_uv_channel));
          weaveTexture.repeat.set(weaveRepeat[0], weaveRepeat[1]);
          weaveTexture.needsUpdate = true;
          baseDetailMaskProbeTextures.set('weave', weaveTexture);
        }
      }
    }
    loadedDetailTextureKey = JSON.stringify([
      detailNormalEndpoint || '', detailMaskEndpoint || '', productionDetailNormal, probeDetailNormal, detailMaskProbe]);
    // 段階に分けた表示の次の段（staged）では、場面と部品の組を入れ替えるまで、今の組（大域の model など）を変えない
    const sceneModel = gltf.scene;
    if (!staged) model = sceneModel;
    if (Number.isInteger(activeBodyKitPartId)) loadedBodyKitOverlays.set(activeBodyKitPartId, bodyKitGltf || null);
    if (bodyKitGltf?.scene) {
      sceneModel.add(bodyKitGltf.scene);
      viewerEvent('body-kit-overlay-added', String(bodyKitOverlay.body_kit_part_id || ''), {
        added_entries: bodyKitOverlay.added_entries || [],
        removed_entries: bodyKitRemovedEntries,
        player_save_state_resolved: bodyKitOverlay.player_save_state_resolved === true,
      });
    }
    applyPartOptionOverlays(sceneModel, partOptionOverlays);
    applyBodyKitWheelShift(sceneModel);
    const placementOverrides = applyPlacementMaterialOverrides(sceneModel);
    if (placementOverrides) viewerEvent('placement-material-overrides', '', {applied: placementOverrides});
    if (wheelSource === 'source-verified' && sourceNeutralResearch && !progressivePartsDeferred()) {
      // BodyKitを含む実描画シーンのGLBを数える。車種専用の期待件数は置かない。
      sourceWheelMaterialAudit.declared = sourceWheelDeclaredMaterialClaims(gltf);
      // 原本GLBのmesh/primitive→material IDとGLTFLoader参照を照合する。
      // WebView2でmetadataだけが消失したときは署名済み原本材質を復元するが、
      // PNGテクスチャを読み込めていない状態は成功扱いしない。
      const sourceWheelMaterialReconcile = await reconcileLoadedSourceWheelMaterials(gltf);
      viewerEvent('source-wheel-material-reconcile', '', sourceWheelMaterialReconcile);
      sourceWheelMaterialAudit.glb = countVerifiedSourceWheelMaps(sceneModel);
      // サーバーから受け取った20等の個数を固定せず、実GLB署名数とローダー結果を照合。
      // 画像が消失した場合は黒円盤のまま成功扱いせず、理由を示して停止する。
      if (!signedWheelSceneReconciled(sourceWheelMaterialReconcile,
          sourceWheelMaterialAudit.declared, sourceWheelMaterialAudit.glb,
          receivedWheelGlbAudit)) {
        throw new Error(`原本WheelのHTTP受信→GLTFLoader材質認識不一致: 受信=${receivedWheelGlbAudit.signedWheelPrimitives} 認識=${sourceWheelMaterialAudit.glb}; 詳細=${sourceWheelMaterialReconcile.reason || '原本材質数とローダー数が不一致'}`);
      }
      viewerEvent('source-wheel-material-declared', '', sourceWheelMaterialAudit.declared);
      viewerEvent('source-wheel-material-glb', '', {
        signedMappedMeshes:sourceWheelMaterialAudit.glb,
        signedMaterials:sourceWheelMaterialAudit.declared.signedMaterials,
        signedWheelPrimitives:sourceWheelMaterialAudit.declared.signedWheelPrimitives,
        recognitionMismatch:sourceWheelMaterialAudit.declared.signedWheelPrimitives > 0
          && sourceWheelMaterialAudit.glb === 0,
        sourceOnly:true, pixelParityApproved:false,
      });
    }
    carbonUvAttributeSummary = summarizeCarbonUvAttributes(sceneModel);
    viewerEvent('carbon-uv-attributes', '', carbonUvAttributeSummary);
    preparePartControls(sceneModel.userData?.lo4_part_options);
    sceneModel.traverse(child => {
      if (!child.isMesh) return;
      const category = meshCategory(child);
      child.userData.lo4_base_visible = category !== 'hidden';
      child.visible = child.userData.lo4_base_visible && meshPartVisible(child);
    });
    sceneModel.updateMatrixWorld(true);
    if (!staged) {
      paintMaterials = [];
      glassMaterials = [];
      variantRoots = new Map();
      variantPaintMaterials = new Map();
      variantGlassMaterials = new Map();
      inspectionWheelGroups = new Map();
      stockWheelAssetInventories = new Map();
    }
    applyLightProfile(materialMode);
    if (materialMode !== 'diagnostic' && !studioEnvironmentTarget) createStudioEnvironment(environmentMode, reflectionAngle);
    const sceneBuildStart = performance.now();
    const projectionBounds = calculateProjectionBounds(sceneModel, renderContract);
    let recoveredPaintCount = 0;
    sceneModel.traverse(child => {
      if (!child.isMesh) return;
      meshCategory(child);
      recoveredPaintCount += child.userData?.lo4_role_recovery === 'trim_uv3_body' ? 1 : 0;
    });
    let stagedBuild = null;
    if (staged) {
      // 新しい部品の組を場面の外で作る（今描いている組・その記録は、入れ替えるまで変えない）
      stagedBuild = buildStagedVariantRoots(sceneModel, projectionBounds, paintTexture, [mask0, mask1, mask2]);
      timings.initialVariantCount = stagedBuild.roots.size;
    } else {
      variantSourceModel = sceneModel;
      variantSourceProjectionBounds = projectionBounds;
      variantSourcePaintTexture = paintTexture;
      variantSourceMasks = [mask0, mask1, mask2];
      // Physical材質のバリエーションは境界とShader復元の基準として保持する。
      // 初期確保する追加バリエーションは現在選択中のものだけ。
      // その他は比較・材質Probeが表示されたときに必要に応じて生成する。
      ensureVariantRoot('physical');
      // PR76のWheel+Tire撮影では完成Physicalシーンだけを生成する。
      // 車体材質モードの二重クローンはCPU/VRAMを浪費するので禁止。
      // 通常Viewerとその表示切替には変更を加えない。
      if (!wheelTireInspectionScope) ensureVariantRoot(materialMode);
      timings.initialVariantCount = variantRoots.size;
    }
    const {meshCount, paintCount, glassCount, wheelCount} = (stagedBuild ? stagedBuild.counts : variantCounts).get('physical');
    // 貼れる面が 0 の車（交通の車）は、塗装の部品が無くても車体の形だけで出す（2026-12-13）
    const noPaintSurfaces = Array.isArray(renderContract?.sections) && renderContract.sections.length === 0;
    if (!meshCount || (!paintCount && !noPaintSurfaces)) {
      throw new Error('The local car conversion did not preserve FH6 livery-bearing paint geometry.');
    }
    timings.sceneBuildMs = Math.round(performance.now() - sceneBuildStart);
    let cameraPose = preloaded?.cameraPose || null;
    if (stagedBuild) {
      // 新しい組で描く材質のシェーダーと画像を、今の組を描きながら作っておき、作り終えたら入れ替える
      const warmStart = performance.now();
      const warm = await warmStagedScene(stagedBuild,
        () => viewerDisposed || progressiveStageViewSettings() !== preloaded.viewSettings);
      if (viewerDisposed) return false;
      if (!warm) throw new Error('progressive-view-settings-changed');
      timings.progressiveWarmMs = Math.round(performance.now() - warmStart);
      timings.progressiveWarmPrograms = warm.newPrograms;
      timings.progressiveWarmTextures = warm.textures;
      timings.progressiveWarmGaps = warm.gaps;
      timings.progressiveWarmLongestMs = warm.longestMs;
      // 入れ替えの時点の視点（利用者が動かしていれば、その視点のまま足す）
      cameraPose = progressiveCameraPose();
      commitStagedScene(stagedBuild);
    }
    model = variantRoots.get('physical') || variantRoots.get(materialMode) || null;
    model?.updateMatrixWorld(true);
    modelBounds = stableInspectionBounds(model);
    cameraFrameBounds = visibleCarCameraBounds(model, modelBounds);
    floor.position.y = inspectionFloorY(activeVehicleAssembly(), modelBounds.min.y) - 0.018;
    contactShadowCatcher.position.y = floor.position.y + 0.0025;
    configureGroundShadow(modelBounds);
    frameModel(cameraFrameBounds);
    const keptPose = cameraPose;
    if (keptPose) {
      // 段階に分けた表示：利用者が動かした視点のまま足す（表示をリセットで戻る位置は、全部そろった車に合わせた位置）
      camera.position.copy(keptPose.position);
      camera.quaternion.copy(keptPose.quaternion);
      camera.up.copy(keptPose.up);
      controls.target.copy(keptPose.target);
      controls.update();
    }
    // 段階に分けた表示の次の段は、入れ替えの時点の面の選び方のまま（足している間に変えられても、その選び方）
    setSectionFilter((staged ? activeSectionFilter : preloaded?.sectionFilter) || restoreViewerReloadState());
    updateCompareControls();
    if (!staged && !wheelTireInspectionScope && (!firstFrameReady || progressiveCanvasHidden)) {
      // この場面の最初の 1 枚の前（初めて開くページ・段を隠している間・差し替えで前の 1 枚を残している間）：
      // 最初の 1 枚で 1 つずつ作るシェーダーを、先に一度にまとめて作る（2026-11-30。warmAllAtOnce）。
      // 作っている間は、作りかけの場面を描かない（sceneWarmInProgress）
      const warmStart = performance.now();
      const {items, textures} = collectWarmWork(stagedVisibleMeshes({roots: variantRoots}));
      // 初めて開くページの 1 段目は、温めの間に次の段が来たら温めを打ち切る（2026-12-01）
      const stageWatch = watchNextStageDuringFirstWarm();
      sceneWarmInProgress = true;
      let warm = null;
      try {
        warm = await warmAllAtOnce(items.filter(item => item.depth), textures,
          () => viewerDisposed || stageWatch.arrived, true);
      } finally {
        sceneWarmInProgress = false;
        stageWatch.stop();
      }
      if (viewerDisposed) return false;
      timings.initialWarmMs = Math.round(performance.now() - warmStart);
      timings.initialWarmPrograms = warm?.newPrograms ?? 0;
      timings.initialWarmTextures = warm?.textures ?? 0;
      if (warm === null && stageWatch.arrived) {
        timings.initialWarmCutForNextStage = 1;
        skipFirstFrame = true;
      }
    }
    phase('scene', t('phase.scene'));
    modelReady = true;
    reportBodyPartsSelection();
    // 運転席の視点：新しい部品で目の位置を求め直し、ボタンの使える・使えないを合わせる（2026-12-07）
    refreshDriverViewAfterModelChange();
    if (skipFirstFrame) {
      skipProgressiveFirstFrame();
      return true;
    }
    console.info(
      `section-aware inspector: ${paintCount} paint (${recoveredPaintCount} recovered trim/UV3 body), ${glassCount} glass, `
      + `${meshCount} local meshes, ${wheelCount} neutral inspection wheels, `
      + `${(renderContract.sections || []).length} livery sections, `
      + `${variantRoots.size} material variants.`
    );
    requestRender();
    return true;
  } catch (error) {
    // 段階に分けた表示の次の段は、呼び出し側が前の段の場面のまま作り直す（ここでは画面をエラーにしない）
    if (staged) throw error;
    failViewer(error?.message || String(error));
  }
}

// カメラ操作イベント自体はGPU描画の完了証明ではない。
// 右側原本Tireの撮影は、選択後の実WebGL2フレームを待つ。
let pendingCameraViewFrame = null;
const CAMERA_VIEW_DIRECTIONS = Object.freeze({
  front: new THREE.Vector3(0, 0, 1),
  back: new THREE.Vector3(0, 0, -1),
  left: new THREE.Vector3(1, 0, 0),
  right: new THREE.Vector3(-1, 0, 0),
  // 見た目は真上視点を維持しつつ、Up Vectorの完全な特異点を避ける。
  top: new THREE.Vector3(0, 1, 0.001),
  bottom: new THREE.Vector3(0, -1, 0.001),
});

function setActiveCameraView(viewName) {
  viewButtons.forEach(button => {
    button.classList.toggle('active', button.dataset.view === viewName);
  });
  // 運転席の向きのボタン（viewName は driver-front 等）
  driverViewButtons.forEach(button => {
    button.classList.toggle('active', `driver-${button.dataset.driverView}` === viewName);
  });
}

function clearCameraViewSelection() {
  setActiveCameraView('');
}

function frameCameraView(viewName) {
  if (!modelBounds) return;
  const direction = viewName === 'home' ? null : CAMERA_VIEW_DIRECTIONS[viewName];
  if (viewName !== 'home' && !direction) return;
  leaveDriverView();
  const damping = controls.enableDamping;
  const rotating = controls.autoRotate;
  controls.enableDamping = false;
  controls.autoRotate = false;
  controls.update();
  frameModel(cameraFrameBounds || modelBounds, direction);
  controls.enableDamping = damping;
  controls.autoRotate = rotating;
  setActiveCameraView(viewName);
  pendingCameraViewFrame = viewName;
  requestRender();
  viewerEvent('camera-view', '', {view: viewName});
}

function selectCameraView(event) {
  frameCameraView(String(event.currentTarget?.dataset?.view || 'home'));
}

function resetView() {
  frameCameraView('home');
}

// ── 運転席からの視点（2026-12-07）────────────────────────────────────────────
// 目の位置は driver-view.mjs が内装の部品（ハンドル・運転席のシート）の位置から求める。目の位置にカメラを置き、
// 見る向きの少し先を回転の中心にする（ドラッグで見回す）。寄る・離れる・平行移動は止め、「拡大」で視野角を狭める。
// 外の視点（斜め・前・後…）・ダブルクリック・自動回転で外の視点へ戻る。
// 状態とボタンは、前の方（homeTarget の後）で宣言している

function driverViewBox(box) {
  return {min: box.min.toArray(), max: box.max.toArray()};
}

// 今描いている車から、ハンドル・シートの部品の箱を集めて目の位置を求める（選んだ部品・ボディキットで見える物だけ）
function currentDriverViewEstimate() {
  if (!model || !modelBounds) return {available: false, reason: 'not_ready'};
  // 車体をひっくり返している間は出さない（2026-12-07、#228・#229 のまとめで決めた）。ひっくり返しは描く間だけカメラと周りに
  // 行列を掛ける作りで、カメラの位置は回した後の座標で持つ。目の位置は回していない車の部品から求めるので、そのまま置くと
  // 逆さの車の車内から外れる。合わせるには目の位置を回し、カメラの上の向きも逆さにする必要があるが、回転の操作
  // （OrbitControls）は上を y に決めて作るので、Viewer 全体の操作に手が入る。下回りを見る機能と車内の視点を同時に
  // 使う場面も無いので、押せなくして理由を出す（求めた目の位置の控えは汚さない）。
  if (vehicleFlipped) return {available: false, reason: 'flipped'};
  if (driverViewEstimate && driverViewEstimateModel === model && driverViewEstimateVersion === trackedResourceVersion) {
    return driverViewEstimate;
  }
  model.updateMatrixWorld(true);
  const steeringWheels = [];
  const seats = [];
  const names = [];
  model.traverse(mesh => {
    if (!mesh.isMesh || mesh.userData?.lo4_base_visible === false || !meshPartVisible(mesh)) return;
    const kind = driverViewPartKind(mesh.userData?.lo4_source_entry, mesh.userData?.lo4_source_mesh_name || mesh.name);
    if (!kind) return;
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    if (!mesh.geometry.boundingBox) return;
    const box = driverViewBox(mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld));
    (kind === 'steering_wheel' ? steeringWheels : seats).push(box);
    if (names.length < 12) names.push(`${kind}:${String(mesh.userData?.lo4_source_entry || mesh.name || '').slice(-60)}`);
  });
  const vehicle = driverViewBox(cameraFrameBounds || modelBounds);
  driverViewEstimate = {...driverEyePosition({steeringWheels, seats, vehicle}),
    steeringWheelParts: steeringWheels.length, seatParts: seats.length, parts: names};
  driverViewEstimateModel = model;
  driverViewEstimateVersion = trackedResourceVersion;
  window.__lo4fh6DriverViewAudit = driverViewEstimate;
  return driverViewEstimate;
}

function driverViewUnavailableText(estimate) {
  const reason = String(estimate?.reason || 'not_ready');
  return t('view.driver_unavailable', {reason: t(`view.driver_reason.${reason}`)});
}

// 運転席のボタンを、今の車で使えるかに合わせる（使えないときは押せなくし、理由を題に出す）
function updateDriverViewButtons() {
  if (!driverViewButtons.length) return;
  const estimate = modelReady ? currentDriverViewEstimate() : null;
  const usable = Boolean(estimate?.available);
  const title = estimate && !usable ? driverViewUnavailableText(estimate) : '';
  for (const button of [...driverViewButtons, driverZoomButton].filter(Boolean)) {
    button.disabled = !usable;
    if (title) button.title = title;
    else button.removeAttribute('title');
  }
  driverZoomButton?.setAttribute('aria-pressed', String(Boolean(driverViewState?.zoomed)));
}

function placeDriverViewCamera() {
  const state = driverViewState;
  if (!state) return;
  // 向きごとの目の位置（後ろは左右のシートの間から、横は少し前へ乗り出して。driver-view.mjs の eyes）
  const eye = new THREE.Vector3().fromArray(state.eyes[state.direction]);
  const direction = new THREE.Vector3().fromArray(DRIVER_VIEW_DIRECTIONS[state.direction]);
  camera.up.set(0, 1, 0);
  camera.fov = driverViewFov(state.zoomed);
  camera.near = DRIVER_VIEW_NEAR;
  camera.updateProjectionMatrix();
  camera.position.copy(eye);
  controls.target.copy(eye).addScaledVector(direction, DRIVER_VIEW_TARGET_DISTANCE);
  controls.minDistance = DRIVER_VIEW_TARGET_DISTANCE * 0.5;
  controls.maxDistance = DRIVER_VIEW_TARGET_DISTANCE * 2;
  controls.enableZoom = false;
  controls.enablePan = false;
  const damping = controls.enableDamping;
  controls.enableDamping = false;
  controls.update();
  controls.enableDamping = damping;
}

function selectDriverView(direction, zoomed = driverViewState?.zoomed || false) {
  if (!modelBounds || !DRIVER_VIEW_DIRECTIONS[direction]) return false;
  const estimate = currentDriverViewEstimate();
  if (!estimate.available) {
    showImageSaveNotice(driverViewUnavailableText(estimate), true);
    viewerEvent('driver-view-unavailable', '', {reason: estimate.reason});
    return false;
  }
  if (controls.autoRotate) {
    // 運転席では自動回転を止める（設定の入・切は変えない。次に開いたときは設定のまま）
    controls.autoRotate = false;
    rotateButton.setAttribute('aria-pressed', 'false');
  }
  driverViewState = {direction, zoomed: Boolean(zoomed), eyes: estimate.eyes};
  placeDriverViewCamera();
  setActiveCameraView(`driver-${direction}`);
  updateDriverViewButtons();
  pendingCameraViewFrame = `driver-${direction}`;
  requestRender();
  viewerEvent('camera-view', '', {view: `driver-${direction}`, zoomed: driverViewState.zoomed,
    eye: estimate.eyes[direction], side: estimate.side, basis: estimate.basis});
  return true;
}

// 外の視点へ戻すときの片付け（画角・寄る・平行移動を元に戻す。位置は呼ぶ側が決める）
function leaveDriverView() {
  if (!driverViewState) return false;
  driverViewState = null;
  camera.fov = EXTERIOR_CAMERA_FOV;
  camera.updateProjectionMatrix();
  controls.enableZoom = true;
  controls.enablePan = true;
  updateDriverViewButtons();
  return true;
}

function selectDriverViewButton(event) {
  void selectDriverView(String(event.currentTarget?.dataset?.driverView || 'front'));
}

function toggleDriverViewZoom() {
  // 外の視点から押したときは、運転席の前を拡大して出す
  if (!driverViewState) {
    void selectDriverView('front', true);
    return;
  }
  void selectDriverView(driverViewState.direction, !driverViewState.zoomed);
}

// 車・部品・ボディキットを替えた後（段に分けた表示の次の段を含む）：運転席にいれば、新しい部品で目の位置を求め直す
function refreshDriverViewAfterModelChange() {
  driverViewEstimate = null;
  if (driverViewState) {
    const state = driverViewState;
    leaveDriverView();
    // 外の視点の初めの位置（ダブルクリックで戻る所）を、外の画角で求め直してから運転席へ戻る
    frameModel(cameraFrameBounds || modelBounds);
    if (!selectDriverView(state.direction, state.zoomed)) frameCameraView('home');
  }
  updateDriverViewButtons();
}
// ────────────────────────────────────────────────────────────────────────────

function toggleAutoRotate() {
  controls.autoRotate = !controls.autoRotate;
  // 運転席で自動回転を入れたら、外の斜めの視点へ戻ってから回す（目の位置の周りでは回さない）
  if (controls.autoRotate && driverViewState) frameCameraView('home');
  rotateButton.setAttribute('aria-pressed', String(controls.autoRotate));
  // 次に開いたときも同じ入・切にするよう、Viewer の設定に保存する（2026-11-28）
  saveViewerDisplaySetting('auto_rotate', controls.autoRotate);
  slideshowControls.rotationChosen(controls.autoRotate);
  if (controls.autoRotate) clearCameraViewSelection();
  requestRender();
}

// スライドショーの間だけ自動回転にし、止めたら元に戻す（2026-12-31。Viewer の設定には保存しない）。starting は再生を始めたとき
function setSlideshowRotation(on, starting) {
  if (starting && driverViewState) frameCameraView('home');
  controls.autoRotate = on === true && !driverViewState;
  rotateButton.setAttribute('aria-pressed', String(controls.autoRotate));
  if (controls.autoRotate) clearCameraViewSelection();
  requestRender();
}

// タイヤ・ホイール・ブレーキの部品の名前（語の頭に wheel・tire・tyre・rim・brake・caliper・rotor がある物）。
// 語の頭で合う物だけなので、steeringWheel のハンドル・pillarTrim の「trim」の中の rim は隠さない（2026-11-28 にブレーキを足した）
const WHEEL_ASSET_WORD = /(^|[^a-z])(wheel|tire|tyre|rim|brake|caliper|rotor)/;
// タイヤ・ホイールと一緒に隠す部品の種類（GameDB の部品の種類）
const WHEEL_ASSET_PART_TYPES = new Set(['WheelStyle', 'Tire', 'Brakes']);

// 最後にタイヤ・ホイール・ブレーキとして出し入れした部品の数（診断の wheels.assets。部品の種類ごと）
let wheelAssetVisibilityStats = {visible: true, byPartType: {}, total: 0};
function setStockWheelAssetVisibility(root, visible) {
  if (!root) return;
  const byPartType = {};
  const otherNames = new Set();
  let total = 0;
  root.traverse(mesh => {
    if (!mesh.isMesh) return;
    const identity = meshIdentity(mesh);
    const partType = String(mesh.userData?.lo4_part_type || '');
    // 語の頭で合う物だけ（steeringWheel のハンドル・pillarTrim の「trim」の中の rim などを、タイヤ・ホイールとして隠さない）
    const wheelLike = WHEEL_ASSET_PART_TYPES.has(partType) || WHEEL_ASSET_WORD.test(identity);
    if (wheelLike && mesh.userData?.lo4_base_visible !== false) {
      mesh.visible = visible && meshPartVisible(mesh);
      const key = partType || 'unknown';
      byPartType[key] = (byPartType[key] || 0) + 1;
      if (!WHEEL_ASSET_PART_TYPES.has(partType) && otherNames.size < 40) otherNames.add(identity.slice(0, 80));
      total += 1;
    }
  });
  wheelAssetVisibilityStats = {visible, byPartType, total, otherNames: [...otherNames]};
}

function toggleWheels() {
  if (viewerDisposed) return;
  wheelsVisible = wheelsCheckbox.checked;
  for (const group of inspectionWheelGroups.values()) group.visible = wheelsVisible;
  if (inspectionWheels) inspectionWheels.visible = wheelsVisible;
  if (wheelSource === 'stock' || wheelSource === 'source-verified') {
    for (const root of variantRoots.values()) setStockWheelAssetVisibility(root, wheelsVisible);
  }
  requestRender();
  viewerEvent('wheels', '', {visible: wheelsVisible, source: wheelSource});
}

function reloadViewerOption(name, value) {
  saveViewerReloadState();
  const url = new URL(window.location.href);
  url.searchParams.set(name, value);
  window.location.replace(url.toString());
}

function restoreViewerReloadState() {
  const state = pendingReloadState;
  pendingReloadState = null;
  if (!state) return 'all';
  // 違う車の控え（読み直しの前の車の番号が分かっていて、今の車と違う）は使わない（2026-12-09）
  const savedCar = Number(state.car_id) || 0;
  if (savedCar > 0 && currentCarId() > 0 && savedCar !== currentCarId()) return 'all';
  const cameraValue = Array.isArray(state.camera) ? state.camera.map(Number) : [];
  const targetValue = Array.isArray(state.target) ? state.target.map(Number) : [];
  if (
    cameraValue.length === 3 && targetValue.length === 3
    && [...cameraValue, ...targetValue].every(Number.isFinite)
  ) {
    camera.position.fromArray(cameraValue);
    controls.target.fromArray(targetValue);
    controls.update();
  }
  const section = String(state.section || 'all');
  const option = sectionFilterSelect
    ? [...sectionFilterSelect.options].find(item => item.value === section)
    : null;
  return option && !option.disabled ? section : 'all';
}

function changeMaterialMode() {
  markDisplayPresetCustom();
  materialMode = materialModeSelect.value;
  setStatus('');
  applyLightProfile(materialMode);
  if (!canCompareMaterials()) compareMode = 'off';
  replaceViewerParam('material', materialMode, 'asset_routing');
  updateCompareControls();
  rebuildStudioEnvironment();
  requestRender();
  viewerEvent('material-mode', '', {materialMode, compareMode: effectiveCompareMode()});
}

function changeCompareMode() {
  markDisplayPresetCustom();
  compareMode = compareModeSelect.value;
  if (!canCompareMaterials()) compareMode = 'off';
  replaceViewerParam('compare', compareMode, 'off');
  updateCompareControls();
  requestRender();
  viewerEvent('compare-mode', '', {compareMode: effectiveCompareMode()});
}

function previewCompareSplit() {
  compareSplitOutput.value = `${Math.round(Number(compareSplitInput.value) || 0)}%`;
}

function changeCompareSplit() {
  markDisplayPresetCustom();
  compareSplit = THREE.MathUtils.clamp(Number(compareSplitInput.value) || 50, 10, 90);
  syncCompareOutputs();
  replaceViewerParam('compare-split', compareSplit, 50);
  updateCompareInfo();
  requestRender();
}

function previewDifferenceGain() {
  const preview = THREE.MathUtils.clamp(Number(differenceGainInput.value) || 6, 1, 12);
  differenceGainOutput.value = `${preview.toFixed(preview % 1 === 0 ? 0 : 1)}×`;
}

function changeDifferenceGain() {
  markDisplayPresetCustom();
  differenceGain = THREE.MathUtils.clamp(Number(differenceGainInput.value) || 6, 1, 12);
  syncCompareOutputs();
  replaceViewerParam('difference-gain', differenceGain, 6);
  updateCompareInfo();
  requestRender();
}

function changeGlassMode() {
  markDisplayPresetCustom();
  reloadViewerOption('glass', glassModeSelect.value);
}

function changeEnvironmentMode() {
  const started = performance.now();
  markDisplayPresetCustom();
  const choice = environmentModeSelect.value;
  // Xbox は home_soft の場面で照明の組だけを変える（上の「場面の照明の組」）
  environmentMode = SCENE_LIGHTING_CHOICES.includes(choice) ? 'home_soft' : choice;
  sceneLighting = SCENE_LIGHTING_CHOICES.includes(choice) ? choice : 'standard';
  if (!reflectionStrengthExplicit) {
    reflectionStrength = defaultReflectionStrengthForEnvironment(environmentMode);
    applyReflectionStrength();
  }
  replaceViewerParam('environment', environmentChoice(), 'home_soft');
  applyEnvironmentPresentation();
  applyLightProfile(materialMode);
  updateCompareControls();
  rebuildStudioEnvironment();
  // ゲーム風・Xbox風・スタジオ風を選んだら保存する（研究・診断用の照明は保存しない。2026-11-28 にスタジオ風を足した）
  const savedName = savedLightingName(choice);
  if (savedName) saveSceneLighting(savedName);
  viewerEvent('environment-mode', '', {environmentMode, sceneLighting, reflectionStrength,
    applyMs: Number((performance.now() - started).toFixed(2))});
}

function previewReflectionAngle() {
  reflectionAngleOutput.value = `${Math.round(Number(reflectionAngleInput.value) || 0)}°`;
}

function changeReflectionAngle() {
  markDisplayPresetCustom();
  reflectionAngle = THREE.MathUtils.clamp(Number(reflectionAngleInput.value) || 0, -90, 90);
  reflectionAngleInput.value = String(reflectionAngle);
  reflectionAngleOutput.value = `${Math.round(reflectionAngle)}°`;
  replaceViewerParam('reflection-angle', reflectionAngle, 0);
  if (environmentMode === 'sweep' || environmentMode === 'reference') rebuildStudioEnvironment();
  viewerEvent('reflection-angle', '', {reflectionAngle});
}


function applyReflectionStrength() {
  // Three.js r185ではmaterial.envMap=nullのPBR材質がscene.environmentからIBLを
  // 受け取る場合、Scene.environmentIntensityを用いる。
  // この構成でmaterial.envMapIntensityを変えても実際の環境反射は変わらないため、
  // r59の0.50〜2.50倍スイープは変化して見えなかった。
  scene.environmentIntensity = sceneEnvironmentIntensity();
  reflectionStrengthInput.value = String(reflectionStrength);
  reflectionStrengthOutput.value = `${reflectionStrength.toFixed(2)}×`;
  requestRender();
}

function previewReflectionStrength() {
  reflectionStrength = THREE.MathUtils.clamp(Number(reflectionStrengthInput.value) || defaultReflectionStrengthForEnvironment(environmentMode), 0.5, 2.5);
  applyReflectionStrength();
}

function changeReflectionStrength() {
  markDisplayPresetCustom();
  reflectionStrength = THREE.MathUtils.clamp(Number(reflectionStrengthInput.value) || defaultReflectionStrengthForEnvironment(environmentMode), 0.5, 2.5);
  reflectionStrengthExplicit = true;
  applyReflectionStrength();
  replaceViewerParam('reflection-strength', reflectionStrength, defaultReflectionStrengthForEnvironment(environmentMode));
  viewerEvent('reflection-strength', '', {reflectionStrength});
}

// 画質の段を変える（2026-11-28）。描画品質・輪郭補正を段の組にし、Viewer の窓では準備の品質（q1〜q4）を作り直して
// 読み直す（設定 quality_preset にも保存する）。ブラウザーで開いたとき（Python の口が無い）は、この頁の描画だけを変える。
async function changeImageQuality() {
  const tier = IMAGE_QUALITY_TIERS[imageQualitySelect.value] ? imageQualitySelect.value : displayPreset;
  await applyImageQualityTier(tier);
}

async function applyImageQualityTier(tier) {
  const profile = IMAGE_QUALITY_TIERS[tier];
  if (!profile) return;
  displayPreset = tier;
  renderQuality = profile.renderQuality;
  aaMode = profile.aaMode;
  imageQualitySelect.value = tier;
  aaModeSelect.value = aaMode;
  replaceViewerParam('render-quality', renderQuality, 'reference');
  replaceViewerParam('aa', aaMode, 'off');
  if (!viewerDisposed) {
    updateRenderInfo();
    requestRender();
  }
  viewerEvent('image-quality', '', {imageQuality: tier, renderQuality, aaMode});
  const nativeApi = window.pywebview?.api;
  if (!nativeApi?.set_quality_preset) {
    if (viewerDisposed) window.location.reload();
    return;
  }
  try {
    setStatus(t('status.quality_rebuild'));
    const result = await nativeApi.set_quality_preset(renderQuality);
    if (!result?.ok) {
      setStatus(t('error.quality_rebuild', {message: developerDetailText(result?.error || 'unknown error')}), true);
      return;
    }
    // 誤りの後（描画を止めた後）は、準備の品質が同じでも読み直して戻る
    if (result.reload || viewerDisposed) {
      if (!viewerDisposed) saveViewerReloadState();
      window.location.reload();
    } else {
      setStatus('');
    }
  } catch (error) {
    setStatus(t('error.quality_rebuild', {message: developerDetailText(error?.message || String(error))}), true);
  }
}

// ---- 研究・診断用の欄の表示の入・切（2026-11-28） ----
// 切（既定）のときは、研究・診断用の欄と描画情報・診断を出さない。タイヤ・ホイール・ブレーキはいつも表示する
// （撮影の道具が URL の wheels=0 で隠す道はそのまま）。入から切にしたときは、研究・診断用で変えた値を既定へ戻す。
let researchMenuVisible = false;
let researchMenuPreferenceApplied = false;
function applyResearchMenuVisibility(visible) {
  researchMenuVisible = visible === true;
  if (showResearchMenuCheckbox) showResearchMenuCheckbox.checked = researchMenuVisible;
  for (const element of researchOnlyElements) {
    element.classList.toggle('hidden', !researchMenuVisible);
    if (!researchMenuVisible && element.tagName === 'DETAILS') element.open = false;
  }
  return researchMenuVisible;
}

function researchValuesChanged() {
  return materialMode !== 'asset_routing' || compareMode !== 'off' || glassMode !== 'game'
    || aaMode !== IMAGE_QUALITY_TIERS[displayPreset].aaMode || activeSectionFilter !== 'all'
    || recoverableShaderContinueToggle?.checked === false;
}

function changeShowResearchMenu() {
  const visible = applyResearchMenuVisibility(showResearchMenuCheckbox.checked);
  try {
    const api = window.pywebview?.api;
    if (api?.save_viewer_show_research_menu) {
      void Promise.resolve(api.save_viewer_show_research_menu(visible)).catch(() => false);
    }
  } catch (_error) {
    // 保存できなくても、この頁の表示は変わる
  }
  viewerEvent('research-menu', '', {visible});
  if (visible) return;
  // 研究用の照明（反射帯・反射スイープ・反射リファレンス）を選んでいたら、ゲーム風へ戻す
  if (['bands', 'sweep', 'reference'].includes(environmentModeSelect.value) && !viewerDisposed) {
    environmentModeSelect.value = 'home_soft';
    changeEnvironmentMode();
  }
  if (!wheelsCheckbox.checked && !viewerDisposed) {
    wheelsCheckbox.checked = true;
    toggleWheels();
  }
  if (recoverableShaderContinueToggle) recoverableShaderContinueToggle.checked = true;
  if (!viewerDisposed && researchValuesChanged()) {
    // 材質・比較・ガラス・面表示・輪郭補正を既定へ戻して読み直す（視点はそのまま）
    saveViewerReloadState();
    const url = new URL(window.location.href);
    for (const name of ['material', 'compare', 'glass', 'section', 'wheels']) url.searchParams.delete(name);
    const tierAA = IMAGE_QUALITY_TIERS[displayPreset].aaMode;
    if (tierAA === 'off') url.searchParams.delete('aa');
    else url.searchParams.set('aa', tierAA);
    try {
      const stored = JSON.parse(window.sessionStorage.getItem('lo4fh6-viewer-reload-state-v1') || '{}');
      stored.section = 'all';
      window.sessionStorage.setItem('lo4fh6-viewer-reload-state-v1', JSON.stringify(stored));
    } catch (_error) {
      // 面表示は読み直した後に既定へ戻らないことがあるだけ
    }
    window.location.replace(url.toString());
  }
}

// ---- 誤りの後の戻り口（2026-11-28） ----
// 誤りで描画を止めた（disposeViewer で操作の受け口を外した）後も、画質を変える・ボディキットを変える・頁を読み直す
// 操作で戻れるようにする。
let recoveryControlsInstalled = false;
function installRecoveryControls() {
  if (recoveryControlsInstalled) return;
  recoveryControlsInstalled = true;
  imageQualitySelect.addEventListener('change', () => { void applyImageQualityTier(imageQualitySelect.value); });
  bodyKitSelect.addEventListener('change', () => {
    const partId = Number(bodyKitSelect.value);
    if (!Number.isInteger(partId)) return;
    const url = new URL(window.location.href);
    url.searchParams.set('body-kit', String(partId));
    url.searchParams.delete('part-selection');
    window.location.replace(url.toString());
  });
  if (renderErrorWarning && !renderErrorWarning.querySelector('button')) {
    const reload = document.createElement('button');
    reload.type = 'button';
    reload.className = 'lo4fh6-render-error-reload';
    reload.textContent = t('error.reload_page');
    reload.addEventListener('click', () => window.location.reload());
    renderErrorWarning.append(' ', reload);
  }
}

function changeRotateSpeed() {
  const value = applyAutoRotateSpeed(rotateSpeedSelect.value);
  // 次に開いたときも同じ速さで回すよう、Viewer の設定に保存する（ブラウザーで開いたときは保存しない）
  try {
    const api = window.pywebview?.api;
    if (api?.save_auto_rotate_speed) void Promise.resolve(api.save_auto_rotate_speed(value)).catch(() => false);
  } catch (_error) {
    // 保存できなくても、この窓の速さは変わる
  }
  requestRender();
  viewerEvent('rotate-speed', '', {multiplier: value, speed: controls.autoRotateSpeed});
}

function changeAAMode() {
  aaMode = aaModeSelect.value;
  replaceViewerParam('aa', aaMode, 'off');
  updateRenderInfo();
  requestRender();
  viewerEvent('aa-mode', '', {aaMode});
}

function changeLanguage() {
  applyLanguage();
  saveViewerDisplaySetting('language', getLanguage());
}

function applyLanguage() {
  setLanguage(languageSelect.value);
  applyTranslations(document);
  updateBodyKitControl();
  updatePartOptionControls();
  updateWheelSizeControls();
  updateOpenPartsControls();
  syncCompareOutputs();
  updateCompareInfo();
  updateRenderInfo();
  updateVehicleInfo();
  updateDemoTitle();
  updateAssemblyInfo();
  updateFinishInfo(activeSectionFilter);
  refreshBuildLabel();
  updateModeLabel();
  refreshGpuPaintStatus();
  updateDriverViewButtons();
  plainPaintMenu.apply();
  openOrderControls.apply();
  slideshowControls.apply();
  requestRender();
}

function changeSectionFilter() {
  const option = sectionFilterSelect?.selectedOptions?.[0];
  if (!option || option.disabled) return;
  markDisplayPresetCustom();
  setSectionFilter(sectionFilterSelect.value);
  viewerEvent('section-filter', '', {section: activeSectionFilter});
}

function resetFromDoubleClick() {
  resetView();
}

/**
 * 同じ3DシーンとGPU最終レンダラーを6方向から順に使用。
 * 保存中はカメラ・ズーム・初期位置・回転設定を退避して必ず復元する。
 * Wheel材質・Tire・C_livery・Glass・UV3等の実装を一切変更しない。
 */
async function requestSixCarViews(format) {
  // 段階に分けた表示：6 方向は、全部の部品がそろってから撮る（2026-11-22）
  if (!viewerDisposed && progressivePending()) {
    setStatus(t('capture.waiting_complete'));
    if (!(await waitForCompleteStage())) return;
  }
  if (viewerDisposed || !modelReady || !firstFrameReady || rmCaptureBusy || rmCaptureFormat || !modelBounds) {
    setStatus(t('capture.six_not_ready'), true);
    return;
  }
  rmCaptureBusy = true;
  for (const button of [captureJpegButton,capturePngButton,sixViewsJpegButton,sixViewsPngButton]) button.disabled = true;
  // 運転席の視点のときは、外の画角に戻してから 6 方向を撮り、撮り終えたら運転席へ戻る（2026-12-07）
  const driverViewToResume = driverViewState ? {...driverViewState} : null;
  if (driverViewToResume) frameCameraView('home');
  const pose = {
    position: camera.position.clone(), up: camera.up.clone(), target: controls.target.clone(),
    quaternion: camera.quaternion.clone(), near: camera.near, far: camera.far, zoom: camera.zoom,
    damping: controls.enableDamping, rotation: controls.autoRotate,
    minDistance: controls.minDistance, maxDistance: controls.maxDistance,
    homePosition: homeCamera.clone(), homeTarget: homeTarget.clone(),
  };
  // 6 方向を描いた後、保存を始める前に元の向きへ戻して描き直す（2026-11-21）。各方向は見えている画面に描いて
  // 読み取るので、戻すのが保存の後だと、保存の窓が開いている間も最後の方向（下面）が画面に残っていた。
  // 同じ処理の中で描き直すので、画面が更新されるときには元の表示になっている。
  let poseRestored = false;
  const restoreSixViewPose = () => {
    if (poseRestored) return;
    poseRestored = true;
    // frameModelが毎回更新するhome位置も含め、元の通常Viewへ必ず戻す。
    camera.position.copy(pose.position); camera.up.copy(pose.up);
    camera.quaternion.copy(pose.quaternion);
    camera.near=pose.near; camera.far=pose.far; camera.zoom=pose.zoom;
    camera.updateProjectionMatrix();
    controls.target.copy(pose.target); controls.minDistance=pose.minDistance;
    controls.maxDistance=pose.maxDistance; controls.enableDamping=false;
    controls.autoRotate=false; controls.update();
    homeCamera.copy(pose.homePosition); homeTarget.copy(pose.homeTarget);
    controls.enableDamping=pose.damping; controls.autoRotate=pose.rotation;
    setVariantVisibility(null);
  };
  try {
    controls.enableDamping = false;
    controls.autoRotate = false;
    // 表示中のGPU解像度を維持する。画像を拡大して架空の高画質としない。
    const width = gl.drawingBufferWidth, height = gl.drawingBufferHeight;
    if (!width || !height || width !== canvas.width || height !== canvas.height) {
      throw new Error('6方向画像のGPU描画サイズが一致しません');
    }
    const viewCanvas = document.createElement('canvas');
    viewCanvas.width = width; viewCanvas.height = height;
    const viewCtx = viewCanvas.getContext('2d');
    if (!viewCtx) throw new Error('各方向の画像読込Canvasを作成できません');
    // 開く部品は閉じた姿勢で撮る（枠は閉じた車で決めている。撮り終えたら今の開け閉めに戻す。2026-12-07）
    const image = withOpenPartsClosed(() => composeSixCarViews({width,height,
      createCanvas: () => document.createElement('canvas'),
      renderView: directionName => {
        const direction = CAMERA_VIEW_DIRECTIONS[directionName];
        if (!direction) throw new Error('未対応のカメラ方向です: ' + directionName);
        const bounds = cameraFrameBounds || modelBounds;
        // 上面・下面だけ撮影時の上方向を原本の車体軸に合わせる。
        // 画像の事後回転ではなくGPUレンダリング時に横向きで大きく収める。
        const overheadUp = directionName === 'top' || directionName === 'bottom'
          ? horizontalOverheadCameraUp(bounds, (x, y, z) => new THREE.Vector3(x, y, z))
          : null;
        frameModel(bounds, direction, overheadUp);
        controls.update();
        if (demoMosaicBody.checked) renderDemoProtected(performance.now());
        else renderSelectedMode(performance.now());
        setVariantVisibility(null);
        if (gl.getParameter(gl.FRAMEBUFFER_BINDING) !== null) {
          throw new Error('6方向GPU描画の標準フレームバッファを復元できません');
        }
        frameBufferImage(viewCtx, bytes => {
          gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,bytes);
          const error = gl.getError();
          if (error !== gl.NO_ERROR) throw new Error('6方向GPU画素取得失敗: ' + error);
        },width,height);
        return viewCanvas;
      },
      // 各マスの見出しは画面の言葉に合わせる（日本語は今までどおり。2026-11-21）
      views:SIX_CAR_VIEWS.map(view => ({...view, label: t(`capture.view.${view.key}`)})),
    }));
    restoreSixViewPose();
    if (demoMosaicBody.checked) renderDemoProtected(performance.now());
    else renderSelectedMode(performance.now());
    setVariantVisibility(null);
    const capturedAt = new Date();
    const name = captureFilename(format, capturedAt).replace('Livery-Viewer-for-FH6-', 'Livery-Viewer-for-FH6-SixViews-');
    // 画像の下に、タイトル・作成者・アップロード日・撮影日時の帯を付けて保存する
    const result = await saveCaptureImage(withCaptureCaption(image, capturedAt),name,
      {format,quality:0.95,downloadFallback:downloadImage,language:getLanguage()});
    if (result.cancelled) showImageSaveNotice(t('capture.six_cancelled'));
    else if (result.requestedOnly) showImageSaveNotice(t('capture.six_download_requested'));
    else showImageSaveNotice(t('capture.six_saved', {path: result.path, bytes: result.bytes, width: result.width, height: result.height}));
  } catch(error) {
    showImageSaveNotice(t('capture.six_failed', {message: captureFailureText(error)}),true);
  } finally {
    // 途中で失敗したときも、元の通常Viewへ必ず戻す（戻し済みなら何もしない）。
    restoreSixViewPose();
    if (driverViewToResume) selectDriverView(driverViewToResume.direction, driverViewToResume.zoomed);
    rmCaptureBusy = false;
    for (const button of [captureJpegButton,capturePngButton,sixViewsJpegButton,sixViewsPngButton]) button.disabled = false;
    requestRender();
  }
}

sixViewsJpegButton.addEventListener('click', () => { void requestSixCarViews('jpeg'); });
sixViewsPngButton.addEventListener('click', () => { void requestSixCarViews('png'); });

function requestRmCapture(format) {
  // 段階に分けた表示：画像の保存も、全部の部品がそろってから（2026-11-22）
  if (!viewerDisposed && progressivePending()) {
    setStatus(t('capture.waiting_complete'));
    void waitForCompleteStage().then(ready => { if (ready) requestRmCapture(format); });
    return;
  }
  if (viewerDisposed || !modelReady || !firstFrameReady || rmCaptureBusy || rmCaptureFormat) {
    setStatus(t('capture.not_ready'), true);
    return;
  }
  rmCaptureFormat = format;
  rmCaptureBusy = true;
  captureJpegButton.disabled = true;
  capturePngButton.disabled = true;
  sixViewsJpegButton.disabled = true;
  sixViewsPngButton.disabled = true;
  requestRender();
}
function finishRmCapture(message, error = false) {
  rmCaptureBusy = false;
  captureJpegButton.disabled = false;
  capturePngButton.disabled = false;
  sixViewsJpegButton.disabled = false;
  sixViewsPngButton.disabled = false;
  showImageSaveNotice(message, error);
}
captureJpegButton.addEventListener('click', () => requestRmCapture('jpeg'));
capturePngButton.addEventListener('click', () => requestRmCapture('png'));
resetButton?.addEventListener('click', resetView);
rotateButton.addEventListener('click', toggleAutoRotate);
lightsButton?.addEventListener('click', toggleLampLights);
wheelsCheckbox.addEventListener('change', toggleWheels);
demoHideTitle.addEventListener('change', changeDemoTextPrivacy);
demoHideSource.addEventListener('change', changeDemoTextPrivacy);
demoMosaicBody.addEventListener('change', changeDemoMosaicPrivacy);
demoMosaicStrength.addEventListener('change', changeDemoMosaicStrength);
demoMosaicStrength.disabled = true;
imageQualitySelect.addEventListener('change', changeImageQuality);
showResearchMenuCheckbox?.addEventListener('change', changeShowResearchMenu);
materialModeSelect.addEventListener('change', changeMaterialMode);
compareModeSelect.addEventListener('change', changeCompareMode);
compareSplitInput.addEventListener('input', previewCompareSplit);
compareSplitInput.addEventListener('change', changeCompareSplit);
differenceGainInput.addEventListener('input', previewDifferenceGain);
differenceGainInput.addEventListener('change', changeDifferenceGain);
glassModeSelect.addEventListener('change', changeGlassMode);
environmentModeSelect.addEventListener('change', changeEnvironmentMode);
hdrLookCheckbox?.addEventListener('change', changeHdrDisplayLook);
lightColorSelect?.addEventListener('change', changeLightColor);
if (lightColorSelect) lightColorSelect.value = lightColor;
garageWallsCheckbox?.addEventListener('change', changeGarageWalls);
studioFloorMirrorSelect?.addEventListener('change', changeStudioFloorMirror);
carReflectionCheckbox?.addEventListener('change', changeCarReflection);
applyCarReflection();
flipVehicleCheckbox?.addEventListener('change', changeVehicleFlip);
if (flipVehicleCheckbox) flipVehicleCheckbox.checked = vehicleFlipped;
if (hdrLookCheckbox) {
  hdrLookCheckbox.checked = hdrDisplayLook;
  hdrLookCheckbox.disabled = !xboxDisplayGamutInstalled;
}
reflectionAngleInput.addEventListener('input', previewReflectionAngle);
reflectionAngleInput.addEventListener('change', changeReflectionAngle);
reflectionStrengthInput.addEventListener('input', previewReflectionStrength);
reflectionStrengthInput.addEventListener('change', changeReflectionStrength);
aaModeSelect.addEventListener('change', changeAAMode);
rotateSpeedSelect?.addEventListener('change', changeRotateSpeed);
languageSelect.addEventListener('change', changeLanguage);
bodyKitSelect.addEventListener('change', changeBodyKit);
sectionFilterSelect?.addEventListener('change', changeSectionFilter);
viewButtons.forEach(button => button.addEventListener('click', selectCameraView));
driverViewButtons.forEach(button => button.addEventListener('click', selectDriverViewButton));
driverZoomButton?.addEventListener('click', toggleDriverViewZoom);
controls.addEventListener('start', clearCameraViewSelection);
controls.addEventListener('change', requestRender);
// 並べて比べる窓では、動かしている側の視点をもう一方へ送る。車の大きさが違っても同じ写り方になるよう、車の中心と
// 大きさに対する割合で送る
if (sideBySide) {
  let leading = false;
  const frame = () => {
    const bounds = cameraFrameBounds || modelBounds;
    return bounds && {center: bounds.getCenter(new THREE.Vector3()), size: bounds.getSize(new THREE.Vector3()).length()};
  };
  // この側を操作している間（つかんでいる間と、ホイール・キーの直後）は、もう一方の視点を受け取らない。もう一方が離した後の
  // 流れ（damping）で動いている間にこの側をつかむと、届いた視点で操作の印が消え、左右の向きがずれたままになった（2026-12-24）
  let held = false;
  let lastInput = -Infinity;
  for (const name of ['pointerdown', 'wheel', 'keydown']) {
    window.addEventListener(name, () => {
      leading = true;
      lastInput = performance.now();
      if (name !== 'pointerdown') return;
      held = true;
      const car = frame();
      if (car) sendPose(car);  // もう一方の流れを、つかんだときの視点で止める
    }, {capture: true, passive: true});
  }
  for (const name of ['pointerup', 'pointercancel', 'blur']) {
    window.addEventListener(name, () => { held = false; }, {capture: true, passive: true});
  }
  controls.addEventListener('change', () => {
    const car = leading && frame();
    if (car) sendPose(car);
  });
  const sendPose = car => {
    const relative = point => point.clone().sub(car.center).divideScalar(car.size).toArray();
    window.parent.postMessage({lo4fh6Camera: {position: relative(camera.position), target: relative(controls.target)}}, '*');
  };
  // 「車体・部品」でキットを替えると、この側のページだけを読み直す。読み終えたら、もう一方の今の視点をもらう
  const asking = setInterval(() => {
    if (!frame()) return;
    clearInterval(asking);
    window.parent.postMessage({lo4fh6CameraRequest: true}, '*');
  }, 300);
  setTimeout(() => clearInterval(asking), 120000);
  window.addEventListener('message', event => {
    if (event.source === window.parent && event.data?.lo4fh6CameraRequest) {
      const ready = frame();
      if (ready) sendPose(ready);
      return;
    }
    const pose = event.source === window.parent && event.data?.lo4fh6Camera;
    const car = pose && frame();
    if (!car || held || performance.now() - lastInput < 300) return;
    leading = false;
    // この側に残っている流れを消してから合わせる
    const damping = controls.enableDamping;
    controls.enableDamping = false;
    controls.update();
    const absolute = values => new THREE.Vector3().fromArray(values).multiplyScalar(car.size).add(car.center);
    camera.position.copy(absolute(pose.position));
    controls.target.copy(absolute(pose.target));
    // もう一方と同じ割合の距離にする（ガレージの壁を出していても、壁の内側へ寄せ直さない）
    garageFramedDistance = camera.position.distanceTo(controls.target);
    controls.update();
    controls.enableDamping = damping;
    clearCameraViewSelection();
    requestRender();
  });
}

function updateRenderInfo() {
  if (!renderInfo) return;
  const drawingBuffer = renderer.getDrawingBufferSize(new THREE.Vector2());
  const paintSize = Array.isArray(renderContract?.paint_size) ? renderContract.paint_size : [];
  const profile = qualityProfile();
  const qualityKey = renderQuality === 'reference'
    ? 'render.reference'
    : renderQuality === 'high'
      ? 'render.high'
      : renderQuality === 'minimum'
        ? 'render.minimum'
        : 'render.standard';
  const atlasText = paintSize.length === 2
    ? t('info.atlas', {
      scale: renderContract?.quality_scale || 1,
      width: paintSize[0],
      height: paintSize[1],
    })
    : '';
  const aaLabel = aaMode === 'off'
    ? t('aa.off')
    : presentationAAEnabled
      ? t('aa.post_mode', {mode: t(`aa_mode.${aaMode}`)})
      : presentationAAFallbackReason
        ? t('aa.fallback')
        : t('aa.off');
  const sectionCompositeSupersample = Math.max(1, Number(renderContract?.section_composite_supersample) || 1);
  const sourceAaText = sectionCompositeSupersample > 1
    ? t('info.source_aa', {scale: sectionCompositeSupersample})
    : '';
  renderInfo.textContent = t('info.render', {
    quality: t(qualityKey),
    width: Math.round(drawingBuffer.x),
    height: Math.round(drawingBuffer.y),
    dpr: renderPixelRatio.toFixed(2),
    atlas: atlasText,
    sourceAa: sourceAaText,
    aa: aaLabel,
  });
  renderInfo.title = presentationAAFallbackReason
    ? t('aa.fallback_reason', {reason: presentationAAFallbackReason})
    : '';
}

function resize() {
  const width = Math.max(1, viewport.clientWidth);
  const height = Math.max(1, viewport.clientHeight);
  const profile = qualityProfile();
  // 資源の予算に収まる画素の数。ウルトラの下限（minimumPixelBudget）は、資源の予算より下に置く（以前は下限が予算より
  // 優先され、予算を超えて止まっていた。2026-11-28）
  const resourcePixelBudget = Math.max(1, (currentGpuBudgetBytes() - modelResourceBytes) * .9 / FRAMEBUFFER_BYTES_PER_PIXEL);
  const pixelBudget = Math.min(profile.pixelBudget, resourcePixelBudget);
  const devicePixelRatio = window.devicePixelRatio || 1;
  const referenceTargetRatio = renderQuality === 'reference'
    ? Math.min(profile.dprCap, Math.max(1, (profile.targetWidth || width) / width))
    : devicePixelRatio;
  const requestedPixelRatio = profile.forceSupersample
    ? Math.max(devicePixelRatio, referenceTargetRatio)
    : devicePixelRatio;
  const pixelRatio = Math.min(
    requestedPixelRatio,
    profile.dprCap,
    Math.sqrt(pixelBudget / (width * height))
  );
  if (width === renderWidth && height === renderHeight && pixelRatio === renderPixelRatio) {
    updateRenderInfo();
    return;
  }
  renderWidth = width;
  renderHeight = height;
  renderPixelRatio = pixelRatio;
  renderer.setPixelRatio(pixelRatio);
  renderer.setSize(width, height, false);
  disposeCompareTargets();
  disposePresentationTargets();
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  updateRenderInfo();
}

function renderFrame(timestamp) {
  animationFrameId = 0;
  if (viewerDisposed || document.hidden) return;
  // 差し替えの間は描かない（前のペイントの最後の 1 枚を見せたままにし、車の無い場面を一瞬も描かない）。
  if (paintSwapInProgress && !modelReady) return;
  // 最初の 1 枚の前にシェーダーをまとめて作っている間は描かない（作り終えたら描き直しを頼む）
  if (sceneWarmInProgress && !modelReady) return;
  // 1 段目の温めを打ち切って次の段を足している間は描かない（隠した 1 段目の 1 枚を描かない。2026-12-01）
  if (progressiveFirstFrameSkipped) return;
  // r402：非同期GPU Paint生成中でも面フィルターやUI操作から描画要求が入る。
  // 最終paintMapの受渡し確認前に、研究用の旧CPU仮画像を表示してはならない。
  // 高リフレッシュレート画面を含め、連続Animationは60Hz以下に制限する。
  if (lastFrameAt && timestamp - lastFrameAt < 15) { requestRender(); return; }
  const delta = lastFrameAt ? Math.min((timestamp - lastFrameAt) / 1000, .1) : 1 / 60;
  lastFrameAt = timestamp;
  renderHealthFrame(timestamp);
  const frameStart = performance.now();
  // 画像の保存は本来の大きさで描く（大きさを変えている途中でも、ここで作り直す）
  if (interactiveResizeActive && rmCaptureFormat) endInteractiveResize();
  if (interactiveResizeActive) updateInteractiveResizeAspect();
  else resize();
  const resizeFinish = performance.now();
  controls.update(delta);
  keepCameraInGarage();
  // 開く部品の開け閉め（2026-12-07）。動いている間は続けて描く
  const openPartsMoving = updateOpenParts(timestamp);
  // 大きさを変えている間は、場面が動いていなければ影の図を描き直さない（影の光は車に付いていて、カメラでは変わらない）。
  // 止まった後の 1 枚で描き直す。
  renderer.shadowMap.autoUpdate = !(interactiveResizeActive && firstFrameReady && !openPartsMoving);
  const controlsFinish = performance.now();
  const profilingFirstFrame = modelReady && !firstFrameReady;
  // r409：表示後に同一WebGLコンテキストで1回だけウォーム描画する。
  // 端末固有のコンパイル済みGPUバイナリは保存せず、Program再利用を計測する。
  const profilingSecondFrame = modelReady && firstFrameReady
    && !Number.isFinite(timings.secondFrameRenderMs);
  const glProfile = (profilingFirstFrame || profilingSecondFrame)
    ? createFirstFrameWebglProfiler(gl) : null;
  const renderPassProfile = profilingFirstFrame ? createFirstFrameRenderPassProfiler(renderer, gl) : null;
  const programsBefore = (profilingFirstFrame || profilingSecondFrame)
    ? (renderer.info.programs?.length || 0) : 0;
  try {
    if (demoMosaicBody.checked && modelReady) renderDemoProtected(timestamp);
    else renderSelectedMode(timestamp);
    setVariantVisibility(null);
    lastRenderableMaterialMode = materialMode;
    if (modelReady) viewport.classList.remove('first-view-pending');
  } catch (error) {
    setVariantVisibility(null);
    if (demoMosaicBody.checked) {
      viewport.classList.remove('demo-vehicle-pending');
      viewport.classList.add('demo-vehicle-failed');
      setStatus(t('demo.error'), true);
      return;
    }
    if (recoverMaterialShaderFailure(error)) return;
    failViewer(error?.message || String(error));
    return;
  } finally {
    // 影の図の描き直しを止めるのはこの 1 枚だけ（ほかの描画は今まで通り）
    renderer.shadowMap.autoUpdate = true;
    if (renderPassProfile) Object.assign(timings, renderPassProfile.finish());
    if (glProfile) {
      const metrics = glProfile.finish();
      if (profilingSecondFrame) {
        timings.secondFrameGlGetProgramInfoLogMs = Number(metrics.firstFrameGlGetProgramInfoLogMs || 0);
        timings.secondFrameGlGetProgramParameterMs = Number(metrics.firstFrameGlGetProgramParameterMs || 0);
        timings.secondFrameGlTextureMs = Number(metrics.firstFrameGlTextureMs || 0);
        timings.secondFrameNewPrograms = Math.max(0, (renderer.info.programs?.length || 0) - programsBefore);
      } else {
        Object.assign(timings, metrics);
      }
    }
    if (profilingFirstFrame) {
      timings.firstFrameProgramsBefore = programsBefore;
      timings.firstFrameProgramsAfter = renderer.info.programs?.length || 0;
    }
  }
  // rM002: 旧r485と同じ最終描画を読み取るだけ。GPUの描画パスを変更しない。
  // アンチエイリアス・材質・ペイント・カメラは直前のrenderSelectedModeが確定済み。
  if (rmCaptureFormat && modelReady) {
    const format = rmCaptureFormat;
    rmCaptureFormat = null;
    try {
      const image = document.createElement('canvas');
      let releaseCaptureEvidence = null;
      const captureFinalFrame = () => {
        const width = gl.drawingBufferWidth, height = gl.drawingBufferHeight;
        if (width !== canvas.width || height !== canvas.height || width <= 0 || height <= 0) {
          throw new Error('GPU描画サイズと保存サイズが一致しません');
        }
        if (gl.getParameter(gl.FRAMEBUFFER_BINDING) !== null) {
          throw new Error('画面以外のGPUバッファが選択されているため保存を中止します');
        }
        image.width = width; image.height = height;
        const ctx = image.getContext('2d');
        if (!ctx) throw new Error('画像保存用Canvasを作成できません');
        frameBufferImage(ctx, bytes => {
          gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, bytes);
          const error = gl.getError();
          if (error !== gl.NO_ERROR) throw new Error(`GPU読取に失敗: ${error}`);
        }, width, height);
        if (releaseSceneCaptureAuditRequested) {
          const auditVariant = sourceWheelMaterialAudit.variants.get(materialMode);
          const counts = variantCounts.get(materialMode) || {};
          const record = evaluateReleaseSceneCapture({
            webgl2:renderer.capabilities.isWebGL2 === true,
            frame:{width,height,pixelReadbackOk:true,defaultFramebuffer:true},
            compareMode:effectiveCompareMode(),demoMosaic:demoMosaicBody.checked,
            paint:{policy:renderContract?.cpu_shadow_policy,
              rasterizer:renderContract?.paint_rasterizer,completed:gpuOnlyPaintCompleted},
            body:{meshCount:counts.meshCount,paintCount:counts.paintCount,glassCount:counts.glassCount},
            wheels:{source:wheelSource,visible:wheelsVisible,
              declaredPrimitives:sourceWheelMaterialAudit.declared?.signedWheelPrimitives,
              receivedPrimitives:receivedWheelGlbAudit?.signedWheelPrimitives,
              loaderRecognized:sourceWheelMaterialAudit.glb,
              retained:auditVariant?.retained,
              submitted:auditVariant?.drawn?.size},
            appearance:{sourceMaterial:sourceNeutralResearch,neutralGrade:sourceLiveryNeutralResearch},
            requireGlass:releaseRequireGlass,
          });
          releaseCaptureEvidence = record;
          window.__lo4fh6ReleaseSceneCaptureAudit = record;
          viewerEvent('release-scene-capture-audit', record.status, record);
        }
        return {width, height};
      };
      // 画面前フレームのonBeforeRenderを使い回さない。受入URLでは撮影フレーム分を実測。
      let releaseCaptureFrameRead = false;
      withReferenceCaptureResolution({
        renderer, gl, cssWidth: renderWidth, cssHeight: renderHeight,
        pixelRatio: renderPixelRatio, reference: renderQuality === 'reference',
        maxPixels: Math.max(1, Math.floor(Math.min(
          qualityProfile().pixelBudget,
          Math.max(0, (currentGpuBudgetBytes() - modelResourceBytes) * .9 / FRAMEBUFFER_BYTES_PER_PIXEL)
        ))),
        renderFrame: () => {
          if (releaseSceneCaptureAuditRequested && !releaseCaptureFrameRead) {
            for (const variant of sourceWheelMaterialAudit.variants.values()) variant.drawn?.clear?.();
          }
          if (demoMosaicBody.checked && modelReady) renderDemoProtected(timestamp);
          else renderSelectedMode(timestamp);
          setVariantVisibility(null);
        },
        capture: () => {
          const result = captureFinalFrame();
          releaseCaptureFrameRead = true;
          return result;
        },
      });
      const capturedAt = new Date();
      const filename = captureFilename(format, capturedAt);
      // 画像の下に、タイトル・作成者・アップロード日・撮影日時の帯を付けて保存する。受け入れの撮影の診断
      // （明示して起動したときだけ）は、GPU の描画と保存した画像の寸法を比べるので、帯を付けない。
      const output = releaseSceneCaptureAuditRequested ? image : withCaptureCaption(image, capturedAt);
      void saveCaptureImage(output, filename, {format, quality: 0.95, downloadFallback: downloadImage, language: getLanguage()})
        .then(async result => {
          // 保存完了の実バイトSHAだけを撮影GPU証拠に結合。所有者の保存先パスは証拠JSONへ記録しない。
          if (releaseSceneCaptureAuditRequested && releaseCaptureEvidence) {
            const api = window.pywebview?.api;
            if (typeof api?.record_release_scene_capture === 'function') {
              const receipt = await api.record_release_scene_capture({
                audit:releaseCaptureEvidence,
                image:{verified:result?.verified===true,format,
                  sha256:result?.sha256??null,bytes:result?.bytes??null,
                  width:result?.width??null,height:result?.height??null},
              });
              viewerEvent('release-scene-capture-receipt', receipt?.ok ? 'verified' : 'failed',
                {status:receipt?.status??null,sha256:receipt?.sha256??null});
              if (!receipt?.ok) console.error('4K撮影証拠の記録に失敗:', receipt?.error || '不明');
            }
          }
          if (result.cancelled) finishRmCapture(t('capture.cancelled'));
          else if (result.requestedOnly) finishRmCapture(t('capture.download_requested'));
          else finishRmCapture(t('capture.saved', {path: result.path, bytes: result.bytes, width: result.width, height: result.height}));
        })
        .catch(error => finishRmCapture(t('capture.failed', {message: captureFailureText(error)}), true));
    } catch (error) {
      finishRmCapture(t('capture.failed', {message: captureFailureText(error)}), true);
    }
  }
  const sceneRenderFinish = performance.now();
  renderedFrames += 1;
  // requestRender() と camera-view 通知はフレーム描画前に発生するため、
  // 撮影者は本イベントの輪位置とフレーム番号を照合してからCanvasを保存する。
  // 元材質・カメラ位置・通常GUI描画には手を加えない。
  if (pendingCameraViewFrame !== null && modelReady
      && renderer.capabilities.isWebGL2 === true
      && !gl.isContextLost() && renderer.info.render.calls > 0) {
    viewerEvent('camera-view-rendered', '', {
      view: pendingCameraViewFrame,
      frame: renderedFrames,
      webgl2: true,
      drawCalls: renderer.info.render.calls,
    });
    pendingCameraViewFrame = null;
  }
  frameTime = performance.now() - frameStart;
  frameTimeTotal += frameTime;
  frameTimePeak = Math.max(frameTimePeak, frameTime);
  if (profilingSecondFrame) {
    timings.secondFrameRenderMs = Math.round(frameTime);
    // 初回Paintの時刻は前のフレームで取得済み。
    // 表示後Warmup描画の計測値で上書きしない。
    if (Number.isFinite(timings.firstPaintOpportunity)) {
      void reportViewerDisplayProfile();
    }
    if (atlasPngProbeRequested && !atlasPngProbeStarted) {
      atlasPngProbeStarted = true;
      timings.gpuAtlasPngProbeRequested = 1;
      // 負荷の高い可逆圧縮は2回の描画成功後まで延期する。
      window.setTimeout(async () => {
        const probeCanvas = atlasPngProbeCanvas;
        atlasPngProbeCanvas = null;
        try {
          const result = !viewerDisposed && probeCanvas
            ? await measureLosslessAtlasPng(probeCanvas, {measureReadback:true}) : null;
          // Timeoutで既に失敗レポートを書いている場合があるため競合させない。
          if (atlasPngProbeFinished) return;
          timings.gpuAtlasPngProbeSucceeded = result?.ok ? 1 : 0;
          timings.gpuAtlasPngProbeFailureCode = result?.ok ? 0 : (result?.failureCode || (viewerDisposed ? 6 : 5));
          if (result?.ok) {
            timings.gpuAtlasPngBytes = result.pngBytes;
            timings.gpuAtlasRawRgbaBytes = result.rawRgbaBytes;
            timings.gpuAtlasPngEncodeMs = result.encodeMs;
            timings.gpuAtlasPngWidth = result.width;
            timings.gpuAtlasPngHeight = result.height;
            // GPU Readbackは別の診断処理。失敗しても表示中のAtlasには影響させない。
            const roundTrip = result.roundTrip;
            timings.gpuAtlasReadbackSucceeded = roundTrip?.ok ? 1 : 0;
            timings.gpuAtlasReadbackFailureCode = roundTrip?.failureCode || 0;
            if (roundTrip?.ok) {
              timings.gpuAtlasReadbackDecodeMs = roundTrip.decodeMs;
              timings.gpuAtlasReadbackDrawMs = roundTrip.drawMs;
              timings.gpuAtlasReadbackCompareMs = roundTrip.compareMs;
              timings.gpuAtlasReadbackComparedComponents = roundTrip.comparedComponents;
              timings.gpuAtlasReadbackMismatchedComponents = roundTrip.mismatchedComponents;
              timings.gpuAtlasReadbackMaxAbsoluteError = roundTrip.maxAbsoluteError;
              timings.gpuAtlasReadbackPixelExact = roundTrip.pixelExact;
            }
            // r416：OPFSへ書くのは合成バイトだけで、実Paint／PNGは絶対に保存しない。
            // 初回Paint後に実施する任意処理であり、Storageが利用できない場合もある。
            const syntheticIo = await measureSyntheticOpfsIo(result.pngBytes);
            if (atlasPngProbeFinished || viewerDisposed) return;
            timings.gpuAtlasSyntheticIoSucceeded = syntheticIo.ok ? 1 : 0;
            timings.gpuAtlasSyntheticIoFailureCode = syntheticIo.failureCode || 0;
            timings.gpuAtlasSyntheticIoCleanupSucceeded = syntheticIo.cleanupSucceeded;
            if (syntheticIo.ok) {
              timings.gpuAtlasSyntheticIoBytes = syntheticIo.bytes;
              timings.gpuAtlasSyntheticIoWriteMs = syntheticIo.writeMs;
              timings.gpuAtlasSyntheticIoReadMs = syntheticIo.readMs;
              timings.gpuAtlasSyntheticIoVerifyMs = syntheticIo.verifyMs;
            }
            // 実際のPNGペイロード容量だけを比較し、Tile保存や表示中Atlasの変更はしない。
            const sparse = await measureSparseAtlasTiles(probeCanvas);
            if (atlasPngProbeFinished || viewerDisposed) return;
            timings.gpuAtlasSparsePngSucceeded = sparse.ok ? 1 : 0;
            timings.gpuAtlasSparsePngFailureCode = sparse.failureCode || 0;
            if (sparse.ok) {
              timings.gpuAtlasSparsePngBytes = sparse.encodedBytes;
              timings.gpuAtlasSparsePngTotalTiles = sparse.totalTiles;
              timings.gpuAtlasSparsePngNonzeroTiles = sparse.nonzeroTiles;
              timings.gpuAtlasSparsePngZeroTiles = sparse.zeroTiles;
              timings.gpuAtlasSparsePngEncodeMs = sparse.encodeMs;
            }
          }
        } catch (_) {
          if (!atlasPngProbeFinished) {
            timings.gpuAtlasPngProbeSucceeded = 0;
            timings.gpuAtlasPngProbeFailureCode = 3;
          }
        } finally {
          if (!atlasPngProbeFinished) {
            atlasPngProbeFinished = true;
            if (!viewerDisposed) void reportViewerDisplayProfile();
          }
        }
      }, 50);
    }
  }
  if (modelReady && !firstFrameReady) {
    firstFrameReady = true;
    reportViewerStage('first_frame');
    if (paintSwapRetired) {
      // 差し替えの新しい場面を描けた。前のペイントの資源を捨てる（新しい材質がシェーダーを使い始めた後なので、
      // シェーダーは捨てられない）。
      const retired = paintSwapRetired;
      paintSwapRetired = null;
      paintSwapInProgress = false;
      window.clearTimeout(paintSwapTimer);
      paintSwapTimer = 0;
      const disposal = disposeRetiredPaintResources(retired);
      // 前の資源を捨てても今の場面は変わらないので、数えた今の場面の画像を使い回す
      disposal.released += releaseUnusedCarriedTextures(disposal.scene.textures);
      releaseProgressiveWarmResources();
      // 段階に分けた表示の後の段・差し替えでも、前の資源を捨てた後に予算を確かめる（超えたら記録する。2026-11-28）
      noteGpuBudget();
      const retiredCounts = {retiredMaterials: retired.materials.size, retiredTextures: retired.textures.size,
        retiredGeometries: retired.geometries.size, kept: disposal.kept, releasedImages: disposal.released};
      if (progressiveRefreshInProgress) {
        progressiveRefreshInProgress = false;
        viewerEvent('progressive-stage-applied', '', {...retiredCounts, generation: progressiveGeneration});
      } else if (carSwapInProgress) {
        // 別の車の最初の 1 枚（段階に分けて渡された車なら、車体の形と塗装だけの段）
        carSwapInProgress = false;
        viewerEvent('car-swapped', '', {...retiredCounts, progressive: progressiveStage});
      } else {
        viewerEvent('paint-swapped', '', retiredCounts);
      }
    }
    // 最初の 1 枚の前に一度に作った影の段の温めの材質を捨てる（描いた影の段の材質が、同じシェーダーを使い始めた後）
    releaseProgressiveWarmResources();
    timings.firstFrame = Math.round(performance.now() - startedAt);
    timings.firstFrameRenderMs = Math.round(frameTime);
    timings.firstFrameResizeMs = Math.round(resizeFinish - frameStart);
    timings.firstFrameControlsMs = Math.round(controlsFinish - resizeFinish);
    timings.firstFrameSceneRenderMs = Math.round(sceneRenderFinish - controlsFinish);
    if (Number.isFinite(timings.scene)) {
      timings.sceneToFirstFrameMs = Math.max(0, timings.firstFrame - timings.scene);
    }
    // 次のAnimation Callbackは画面表示可能になる最初の機会の概算であり、
    // 実測のDisplay Scanout時刻ではない。
    window.requestAnimationFrame(() => {
      if (viewerDisposed) return;
      timings.firstPaintOpportunity = Math.round(performance.now() - startedAt);
      // r409の同一コンテキスト内Warm Cache調査には追加描画が1回必要。
      // この時点で通常の厳密なPaint描画は完了している。
      requestRender();
      // 初回Shader失敗は既存の同期Three.js例外処理に任せる。
      // 2フレーム目の計測とレポート保存は通常経路で継続する。
    });
    if (atlasPngProbeRequested) {
      window.setTimeout(() => {
        if (viewerDisposed || atlasPngProbeFinished) return;
        // 表示レポート全体を永久に止めるのではなく、安全に失敗として処理する。
        atlasPngProbeFinished = true;
        timings.gpuAtlasPngProbeRequested = 1;
        if (timings.gpuAtlasPngProbeSucceeded === 1) {
          // r413：任意のTile処理だけがTimeoutしても、有効な全体PNG計測値は保持する。
          timings.gpuAtlasSparsePngSucceeded = 0;
          timings.gpuAtlasSparsePngFailureCode = 5;
        } else {
          timings.gpuAtlasPngProbeSucceeded = 0;
          // 7：Encode Callbackが診断時間の上限内に終了しなかった。
          // 8：後続フレームを予約できなかった。
          timings.gpuAtlasPngProbeFailureCode = atlasPngProbeStarted ? 7 : 8;
        }
        void reportViewerDisplayProfile();
      }, 30000);
    }
    for (const delayMs of [250, 1000, 3000]) {
      window.setTimeout(() => { if (!viewerDisposed && !viewerDisplayReportSaved) void reportViewerDisplayProfile(); }, delayMs);
    }
    window.clearTimeout(loadTimeout);
    if (stockOnlyGpuSession) {
      const stockGpuValid = renderer.capabilities.isWebGL2 === true
        && !gl.isContextLost() && gl.getError() === gl.NO_ERROR
        && renderer.info.render.triangles > 0 && stockOnlyGpuSession.visibleMeshes > 0
        && stockOnlyGpuSession.submittedBodyMeshes > 0;
      if (!stockGpuValid) {
        failViewer(t('error.stock_frame_check'));
        return;
      }
      viewerEvent('stock-body-gpu-first-frame', '', {
        ...stockOnlyGpuSession,
        webgl2:true, triangles:renderer.info.render.triangles,
        // 実GPUフレームのみ。Xbox見た目・Windows GUI・公開は別判定。
        xboxApproved:false, releaseApproved:false,
      });
    }
    const progressiveState = {stage: progressiveStage, generation: progressiveGeneration};
    // 途中の段なら描画の画面を隠したまま、全部そろった最初の 1 枚なら見せる（この描画と同じ処理の中で切り替えるので、
    // 途中の段の 1 枚は画面に出ない。2026-11-28）
    updateProgressiveCanvasVisibility();
    if (progressiveCanvasHidden) {
      // 途中の段を裏で描いた（画面には出していない）。最初の 1 枚の合図は、全部そろって画面に出たときに出す
      viewerEvent('progressive-stage-warmed', '', {progressive: progressiveState});
    } else if (!firstViewReported) {
      // 画面に最初の 1 枚が出た（初めて開く車も、全部そろった 1 枚。続けて ready を出す）
      firstViewReported = true;
      reportViewerStage('first_view');
      viewerEvent('first-view', '', {progressive: progressiveState});
      // 次のペイント・車への入れ替えのため、区画の描き方の糸を立てておく（描いた後の暇なときに。2026-11-28 の 3 回目）
      window.setTimeout(() => {
        if (viewerDisposed) return;
        prewarmPlanWorkers();
        try {
          swapMeshWorkerInstance();
        } catch (_error) {
          // 立てられなければ、入れ替えのときに今までどおり頼む
        }
      }, 0);
    }
    if (progressivePartsDeferred()) {
      setStatus(t(progressiveStage === 'parts' ? 'status.progressive_wheels' : 'status.progressive_pending'));
      void waitForProgressiveStage(progressiveStage, progressiveGeneration);
    } else {
      setStatus('');
      reportViewerStage('complete');
      slideshowControls.shown();
      // 全部そろった（撮影の道具はこの合図を待つ）
      viewerEvent('ready', '', {progressive: progressiveState});
      settleCompleteStageWaiters(true);
    }
  }
  // 途中の段を隠している間は続けて描かない（次の段の下ごしらえは、描画とは別の合間で進む）
  if (!progressiveCanvasHidden && (controls.autoRotate || effectiveCompareMode() === 'flicker' || openPartsMoving)) {
    requestRender();
  }
}

function requestRender() {
  if (!viewerDisposed && !document.hidden && !animationFrameId) {
    renderRequests += 1;
    animationFrameId = requestAnimationFrame(renderFrame);
  }
}

// 大きさを変えている間の 1 枚：描画面はそのまま、カメラの縦横比だけを今の大きさに合わせる
function updateInteractiveResizeAspect() {
  const aspect = Math.max(1, viewport.clientWidth) / Math.max(1, viewport.clientHeight);
  if (camera.aspect !== aspect) {
    camera.aspect = aspect;
    camera.updateProjectionMatrix();
  }
}

function endInteractiveResize() {
  window.clearTimeout(interactiveResizeTimer);
  interactiveResizeTimer = 0;
  interactiveResizeActive = false;
}

// 最後の大きさの変更から RESIZE_SETTLE_MS 経った：今の大きさで描画面と描画の目標を作り直して 1 回描く
function settleInteractiveResize() {
  endInteractiveResize();
  if (viewerDisposed) return;
  resize();
  requestRender();
}

function handleResize() {
  // まだ 1 回も大きさを決めていないときは、すぐに作る
  if (!renderWidth) {
    resize();
    requestRender();
    return;
  }
  interactiveResizeActive = true;
  window.clearTimeout(interactiveResizeTimer);
  interactiveResizeTimer = window.setTimeout(settleInteractiveResize, RESIZE_SETTLE_MS);
  requestRender();
}

function handleVisibilityChange() {
  lastFrameAt = 0;
  if (document.hidden && animationFrameId) {
    cancelAnimationFrame(animationFrameId);
    animationFrameId = 0;
  } else {
    resize();
    requestRender();
  }
}

function releaseRendererContext() {
  if (rendererContextReleased) return;
  rendererContextReleased = true;
  renderer.renderLists.dispose();
  renderer.dispose();
  renderer.forceContextLoss();
}

function disposeViewer(releaseContext = true) {
  if (!viewerDisposed) {
    viewerDisposed = true;
    window.clearTimeout(loadTimeout);
    endInteractiveResize();
    loadAbort.abort();
    settleCompleteStageWaiters(false);
    if (animationFrameId) cancelAnimationFrame(animationFrameId);
    animationFrameId = 0;
    controls.removeEventListener('change', requestRender);
    controls.dispose();
    resetButton?.removeEventListener('click', resetView);
    rotateButton.removeEventListener('click', toggleAutoRotate);
    lightsButton?.removeEventListener('click', toggleLampLights);
    rmCaptureFormat = null;
    wheelsCheckbox.removeEventListener('change', toggleWheels);
    demoHideTitle.removeEventListener('change', changeDemoTextPrivacy);
    demoHideSource.removeEventListener('change', changeDemoTextPrivacy);
    demoMosaicBody.removeEventListener('change', changeDemoMosaicPrivacy);
    demoMosaicStrength.removeEventListener('change', changeDemoMosaicStrength);
    demoVehicleMosaic?.dispose();
    demoVehicleMosaic = null;
    imageQualitySelect.removeEventListener('change', changeImageQuality);
    materialModeSelect.removeEventListener('change', changeMaterialMode);
    compareModeSelect.removeEventListener('change', changeCompareMode);
    compareSplitInput.removeEventListener('input', previewCompareSplit);
    compareSplitInput.removeEventListener('change', changeCompareSplit);
    differenceGainInput.removeEventListener('input', previewDifferenceGain);
    differenceGainInput.removeEventListener('change', changeDifferenceGain);
    glassModeSelect.removeEventListener('change', changeGlassMode);
    environmentModeSelect.removeEventListener('change', changeEnvironmentMode);
    reflectionAngleInput.removeEventListener('input', previewReflectionAngle);
    reflectionAngleInput.removeEventListener('change', changeReflectionAngle);
    reflectionStrengthInput.removeEventListener('input', previewReflectionStrength);
    reflectionStrengthInput.removeEventListener('change', changeReflectionStrength);
    languageSelect.removeEventListener('change', changeLanguage);
    bodyKitSelect.removeEventListener('change', changeBodyKit);
    sectionFilterSelect?.removeEventListener('change', changeSectionFilter);
    viewButtons.forEach(button => button.removeEventListener('click', selectCameraView));
    driverViewButtons.forEach(button => button.removeEventListener('click', selectDriverViewButton));
    driverZoomButton?.removeEventListener('click', toggleDriverViewZoom);
    controls.removeEventListener('start', clearCameraViewSelection);
    window.removeEventListener('dblclick', resetFromDoubleClick);
    window.removeEventListener('resize', handleResize);
    document.removeEventListener('visibilitychange', handleVisibilityChange);
    canvas.removeEventListener('webglcontextlost', handleContextLost);
    selectedPartOptions.clear();
    selectablePartGroups.clear();
    trackedSkeletons.forEach(skeleton => skeleton.dispose());
    trackedGeometries.forEach(geometry => geometry.dispose());
    trackedMaterials.forEach(material => material.dispose());
    trackedTextures.forEach(texture => {
      texture.dispose();
      if (typeof texture.image?.close === 'function') texture.image.close();
    });
    trackedSkeletons.clear();
    trackedGeometries.clear();
    trackedMaterials.clear();
    trackedTextures.clear();
    if (studioEnvironmentTarget) {
      studioEnvironmentTarget.dispose();
      studioEnvironmentTarget = null;
    }
    // ゲームのガレージ・スタジオの映り込みの立方体（2026-12-13・2026-12-23）
    for (const texture of gameEnvironmentCubes.values()) texture?.dispose();
    gameEnvironmentCubes.clear();
    studioBackdropUniforms.lo4Cube.value = null;
    studioBackdrop.geometry.dispose();
    studioBackdrop.material.dispose();
    // スタジオの床の鏡写しの画像と、止まった後に描き直す時計（2026-12-23）
    clearTimeout(studioMirrorState.settleTimer);
    clearTimeout(studioMirrorState.warmTimer);
    studioMirrorTarget.dispose();
    studioMirrorMotionTarget.dispose();
    disposeCompareTargets();
    disposePresentationTargets();
    compareCompositeScene = null;
    compareCompositeCamera = null;
    compareCompositeMaterial = null;
    presentationCompositeScene = null;
    presentationCompositeCamera = null;
    presentationCompositeMaterial = null;
    scene.environment = null;
    scene.clear();
    model = null;
    inspectionWheels = null;
    modelBounds = null;
    cameraFrameBounds = null;
    paintMaterials = [];
    glassMaterials = [];
    variantRoots.clear();
    variantPaintMaterials.clear();
    variantGlassMaterials.clear();
    variantCounts.clear();
    variantSourceModel = null;
    variantSourceProjectionBounds = null;
    variantSourcePaintTexture = null;
    variantSourceMasks = null;
    inspectionWheelGroups.clear();
    stockWheelAssetInventories.clear();
  }
  if (releaseContext) releaseRendererContext();
  return viewerDiagnostics();
}

function bodyPartsDiagnostics() {
  // ページの初期化の途中（一覧の変数を作る前）に呼ばれても、診断を止めない
  try {
    return bodyPartsDiagnosticsUnchecked();
  } catch (_error) {
    return null;
  }
}
function bodyPartsDiagnosticsUnchecked() {
  const overlays = new Set();
  const bodyKitScenes = new Set();
  for (const root of variantRoots.values()) {
    root.traverse(child => {
      if (child.userData?.lo4_part_option_overlay) overlays.add(String(child.userData.lo4_part_option_overlay));
      if (String(child.name || '').startsWith('body-kit overlay')) bodyKitScenes.add(String(child.name));
    });
  }
  return {...bodyPartsSelection(), activeBodyKit: activeBodyKitPartId,
    bodyKitCatalog: bodyKitVariantCatalog.map(item => Number(item.body_kit_part_id)),
    partFamilies: partOptionCatalog.map(entry => entry.family),
    sceneOverlays: [...overlays].sort(), bodyKitScenes: [...bodyKitScenes].sort()};
}

function viewerDiagnostics() {
  return {
    disposed: viewerDisposed,
    contextReleased: rendererContextReleased,
    animationActive: Boolean(animationFrameId),
    ready: firstFrameReady && !progressivePending(),
    firstView: firstViewReported,
    progressive: {stage: progressiveStage, generation: progressiveGeneration, refreshing: progressiveRefreshInProgress},
    stockBodyOnly: stockOnlyGpuSession ? {...stockOnlyGpuSession} : null,
    wheels: {
      source: wheelSource,
      visible: (wheelSource === 'stock' || wheelSource === 'source-verified') ? wheelsVisible : (inspectionWheels?.visible ?? wheelsVisible),
      proxyCount: inspectionWheels?.children.length || 0,
      stockInventories: Object.fromEntries(stockWheelAssetInventories),
      assets: wheelAssetVisibilityStats,
    },
    timings: {...timings},
    // 「車体・部品」の選択と、場面に入っている部品の重ね・ボディキットの重ね（引き継ぎの確かめ。2026-11-30）
    bodyParts: bodyPartsDiagnostics(),
    lights: {on: lampLightsOn, materials: lampLightMaterials.size,
      projectors: [...lampLightMaterials].filter(material => material.userData.lo4LampProjectorGlow).length},
    swatchTextures: {...swatchTextureStats},
    partAo: {...partAoStats},
    bytes: resourceBytesForDiagnostics(),
    device: {
      ...graphicsDevice,
      pixelRatio: renderPixelRatio,
      fpsSample: renderHealthLastSample,
      anisotropy: qualityProfile().anisotropy,
    },
    quality: {
      scale: renderContract?.quality_scale || 1,
      source: renderContract?.quality_source || '',
      paintSize: renderContract?.paint_size || [],
      renderQuality,
      aaMode,
      displayPreset,
      materialMode,
      glassMode,
      environmentMode,
      sceneLighting,
      reflectionAngle,
      reflectionStrength,
      groundShadow: {
        requested: groundShadowRequested,
        enabled: groundShadowEnabledForPresentation(),
        mapSize: groundShadowMapSize(),
        type: 'PCFShadowMap',
        receiver: 'ShadowMaterial',
        strength: groundShadowStrength,
      },
      sceneEnvironmentIntensity: scene.environmentIntensity,
      presentationAAEnabled,
      presentationAAFallbackReason,
      presentationAAProfile: presentationAAProfile(),
      sectionCompositeSupersample: Math.max(1, Number(renderContract?.section_composite_supersample) || 1),
      compareMode: effectiveCompareMode(),
      compareSplit,
      differenceGain,
      activeSectionFilter,
      paintBindingCount: Array.isArray(renderContract?.paint_bindings) ? renderContract.paint_bindings.length : 0,
      dprCap: qualityProfile().dprCap,
      pixelBudget: qualityProfile().pixelBudget,
    },
    tracked: {
      geometries: trackedGeometries.size,
      materials: trackedMaterials.size,
      textures: trackedTextures.size,
      skeletons: trackedSkeletons.size,
    },
    renderer: {
      geometries: renderer.info.memory.geometries,
      textures: renderer.info.memory.textures,
      programs: renderer.info.programs?.length || 0,
    },
    rendering: {
      requests: renderRequests,
      frames: renderedFrames,
      cpuFrameMs: frameTime,
      meanCpuFrameMs: renderedFrames ? frameTimeTotal / renderedFrames : 0,
      peakCpuFrameMs: frameTimePeak,
      calls: renderer.info.render.calls,
      triangles: renderer.info.render.triangles,
    },
  };
}

function handleContextLost(event) {
  event.preventDefault();
  if (viewerDisposed) return;
  const detail = 'after_stage=' + latestViewerStage;
  setStatus(t('error.webgl_context_lost'), true);
  const delivered = reportViewerStage('context_lost', detail);
  try { viewerEvent('context-lost', detail); } catch (_ignored) {}
  let finalized = false;
  const finish = () => { if (!finalized) { finalized = true; disposeViewer(false); } };
  const timeout = window.setTimeout(finish, 900);
  Promise.resolve(delivered).finally(() => { window.clearTimeout(timeout); finish(); });
}

renderer.debug.onShaderError = () => { throw new Error('The graphics device could not compile the livery shader.'); };
canvas.addEventListener('webglcontextlost', handleContextLost);

window.addEventListener('dblclick', resetFromDoubleClick);
window.addEventListener('resize', handleResize);
document.addEventListener('visibilitychange', handleVisibilityChange);
window.addEventListener('pagehide', disposeViewer);
window.addEventListener('beforeunload', disposeViewer);
window.__lo4fh6DisposeViewer = disposeViewer;
window.__lo4fh6ViewerDiagnostics = viewerDiagnostics;
// 作ったシェーダーの一覧（材質の名前・鍵・使う材質の数）。開発の測り（シェーダーの種類を減らす調べ）に使う。
// ガレージの壁・車体のひっくり返しの確かめ用（撮影の道具が読む。2026-12-07）
window.__lo4fh6GarageFlipProbe = () => ({
  garageShown: garageRoom.visible, garageOn: garageWallsOn, flipped: vehicleFlipped, inner: GARAGE_INNER,
  lift: garageRoom.position.y, floorY: floor.position.y, framedDistance: garageFramedDistance,
  camera: camera.position.toArray(), target: controls.target.toArray(), flipTop: vehicleFlipTop,
  displayedBounds: modelBounds ? (b => [b.min.toArray(), b.max.toArray()])(displayedVehicleBounds(modelBounds)) : null,
  groundAo: carGroundAo.visible, lightPool: carLightPool.visible,
});
// 部品の材質の確かめ（撮影の道具が読む。2026-12-22）：部品の名前・元のファイルが pattern に合う部品ごとに、
// 結び付け・材質の種類・色・粗さ・金属度・上塗り・映り込みの強さ・画像の有無・描く順を返す。
// 面（三角形の巻き）から求めた法線と頂点の法線の合い方（内積の中央値・負の割合）と、法線の長さ・接線の有無
function materialProbeNormals(object) {
  const geometry = object.geometry;
  const position = geometry?.getAttribute('position');
  const normal = geometry?.getAttribute('normal');
  if (!position || !normal) return null;
  const index = geometry.index;
  const count = index ? index.count / 3 : position.count / 3;
  const step = Math.max(1, Math.floor(count / 4000));
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  const dots = [];
  let minLength = Infinity, maxLength = 0;
  for (let t = 0; t < count; t += step) {
    const i0 = index ? index.getX(t * 3) : t * 3, i1 = index ? index.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = index ? index.getX(t * 3 + 2) : t * 3 + 2;
    a.fromBufferAttribute(position, i0); b.fromBufferAttribute(position, i1); c.fromBufferAttribute(position, i2);
    const face = b.sub(a).cross(c.sub(a));
    if (face.lengthSq() < 1e-16) continue;
    face.normalize();
    n.set(0, 0, 0);
    for (const i of [i0, i1, i2]) {
      const v = new THREE.Vector3().fromBufferAttribute(normal, i);
      minLength = Math.min(minLength, v.length()); maxLength = Math.max(maxLength, v.length());
      n.add(v);
    }
    dots.push(face.dot(n.normalize()));
  }
  dots.sort((x, y) => x - y);
  const round = value => Math.round(value * 1000) / 1000;
  return {median: dots.length ? round(dots[dots.length >> 1]) : null,
    negative: dots.length ? round(dots.filter(value => value < 0).length / dots.length) : null,
    low: dots.length ? round(dots.filter(value => value < 0.5).length / dots.length) : null,
    length: [round(minLength), round(maxLength)], tangent: Boolean(geometry.getAttribute('tangent')),
    side: (Array.isArray(object.material) ? object.material[0] : object.material)?.side ?? null,
    determinant: round(object.matrixWorld.determinant())};
}
// 確かめの口が返す、材質の塗装の層の uniform（数・真偽・色だけ）。
function materialProbeLayerUniforms(material) {
  const uniforms = material?.userData?.lo4Uniforms || {};
  const out = {};
  for (const [key, entry] of Object.entries(uniforms)) {
    if (!/^lo4(Factory|Clearcoat|Flake(Fraction|Strength|Roughness)|BaseClearcoat|Flop(Enabled|Strength))/.test(key)) continue;
    const value = entry?.value;
    if (typeof value === 'number' || typeof value === 'boolean') out[key] = Math.round(Number(value) * 1000) / 1000;
    else if (value?.isColor) out[key] = `#${value.getHexString()}`;
  }
  return out;
}

window.__lo4fh6MaterialProbe = (pattern = '') => {
  const test = new RegExp(pattern || '.', 'i');
  const rows = [];
  scene.traverse(object => {
    if (!object.isMesh) return;
    const name = String(object.name || '');
    const entry = String(object.userData?.lo4fh6_source_entry || '');
    if (!test.test(`${name} ${entry}`)) return;
    const material = Array.isArray(object.material) ? object.material[0] : object.material;
    const round = value => (Number.isFinite(value) ? Math.round(value * 1000) / 1000 : null);
    let shown = true;
    let top = object;
    for (let node = object; node; node = node.parent) {
      if (!node.visible) shown = false;
      if (node.parent && node.parent !== scene) top = node.parent;
    }
    const chain = [];
    for (let node = object.parent; node && node !== scene; node = node.parent) chain.push(`${node.name || node.type}${node.visible ? '' : '(hidden)'}`);
    rows.push({name, entry, visible: object.visible, shown, root: `${top.name || top.type}:${top.id}`, chain: chain.join('<'),
      materialId: material?.uuid?.slice(0, 8) || null, uv3: Boolean(object.geometry?.getAttribute('uv3')),
      userData: Object.fromEntries(Object.entries(material?.userData || {}).filter(([, v]) => v === null
        || ['number', 'string', 'boolean'].includes(typeof v)).slice(0, 80)),
      meshUserData: Object.fromEntries(Object.entries(object.userData || {}).filter(([, v]) => v === null
        || ['number', 'string', 'boolean'].includes(typeof v)).slice(0, 120)),
      vertexColors: Boolean(material?.vertexColors), customProgram: String(material?.customProgramCacheKey?.() || '').slice(0, 80),
      binding: String(object.userData?.lo4fh6_material_binding_hash || object.userData?.lo4_material_binding_hash || ''),
      materialName: String(object.userData?.lo4fh6_material_name || object.userData?.lo4_material_name || ''),
      type: material?.type || '', color: material?.color ? `#${material.color.getHexString()}` : null,
      roughness: round(material?.roughness), metalness: round(material?.metalness),
      clearcoat: round(material?.clearcoat), clearcoatRoughness: round(material?.clearcoatRoughness),
      envMapIntensity: round(material?.envMapIntensity), map: Boolean(material?.map),
      normalMap: Boolean(material?.normalMap), roughnessMap: Boolean(material?.roughnessMap),
      transparent: Boolean(material?.transparent), depthWrite: material?.depthWrite !== false,
      renderOrder: object.renderOrder, materialKey: String(material?.userData?.lo4MaterialKey || material?.name || ''),
      slotKind: object.userData?.manufacturerSlotMaterialKind || null,
      // 塗装の層の値（工場出荷色の 2 つの層・上塗り。2026-12-23 の調べで足した）
      layers: materialProbeLayerUniforms(material),
      plate: object.userData?.lo4fh6_factory_livery_sticker_shown === true,
      normals: materialProbeNormals(object),
      bounds: (box => box.isEmpty() ? null : [box.min.toArray(), box.max.toArray()]
        .map(point => point.map(value => Math.round(value * 1000) / 1000)))(new THREE.Box3().setFromObject(object))});
  });
  return rows;
};
window.__lo4fh6ProgramInventoryProbe =() => (renderer.info.programs || []).map(p => ({name: p.name, cacheKey: p.cacheKey, usedTimes: p.usedTimes}));
window.__lo4fh6ViewerBooted = true;
window.clearTimeout(window.__lo4fh6ViewerBootTimer);
updateCompareControls();
// 最初の読み込みの前からある資源（床など）は、同じ車の次のペイントへの差し替えでも捨てない。
capturePaintSwapBaseline();
loadPackage();
installGpuLiveryRuntimeCapabilityHandshake();
resize();
requestRender();
