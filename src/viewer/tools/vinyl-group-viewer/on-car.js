// 車に貼って見る（2026-12-04）：車・下地・面・大きさを選び、仮のペイントを作って 3D の Viewer で開く。
// 開いている 3D の窓があれば、その窓が入れ替わる。車の一覧はサーバーの api/cars、開くのは窓（pywebview）の API。
import {t} from './i18n.js';

const SECTIONS = ['Left', 'Right', 'Top', 'Front', 'Back'];
const NUMBERS = [['size', 100, 5, 1000, 5], ['x', 0, -200, 200, 1], ['y', 0, -200, 200, 1], ['rotation', 0, -360, 360, 5]];

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export class OnCarPanel {
  constructor({fetchJson, showStatus}) {
    this.fetchJson = fetchJson;
    this.showStatus = showStatus;
    this.cars = null;      // 一覧（最初に開いたときに読む）
    this.error = '';
    this.choice = {car: 0, search: '', base: '', sections: ['Left', 'Right'], mirror_right: false,
      ...Object.fromEntries(NUMBERS.map(([name, value]) => [name, value]))};
    this.busy = false;
  }

  get available() {
    return Boolean(window.pywebview?.api?.show_group_on_car);
  }

  // 使っていそうなペイントの車を、利用者が車を選ぶまで選んでおく
  suggestCar(carId) {
    if (this.touched || !carId || this.choice.car === carId) return;
    this.choice.car = carId;
    this.render();
  }

  async load() {
    if (this.cars || this.loading) return;
    this.loading = true;
    try {
      this.cars = (await this.fetchJson('cars')).cars;
      if (!this.choice.car && this.cars.length) {
        this.choice.car = this.cars.reduce((most, car) => car.paints.length > most.paints.length ? car : most).id;
      }
    } catch (error) {
      this.error = error.detail || String(error?.message || error);
    }
    this.loading = false;
    this.render();
  }

  mount(body, groupId) {
    this.body = body;
    this.groupId = groupId;
    this.render();
    void this.load();
  }

  field(label, control, hint) {
    const row = element('label', 'vg-oncar-field');
    row.append(element('span', '', label), control);
    if (hint) row.title = hint;
    return row;
  }

  carName(car) {
    return car.paints.length ? t('oncar.car_with_paints', {name: car.name, count: car.paints.length}) : car.name;
  }

  fillCars(select) {
    const words = this.choice.search.toLowerCase().split(/\s+/).filter(Boolean);
    const found = this.cars.filter(car => words.every(word => car.name.toLowerCase().includes(word)));
    if (!found.some(car => car.id === this.choice.car)) this.choice.car = found[0]?.id || 0;
    select.replaceChildren(...found.map(car => new Option(this.carName(car), car.id, false, car.id === this.choice.car)));
  }

  fillBases(select) {
    const paints = this.cars.find(car => car.id === this.choice.car)?.paints || [];
    if (!paints.some(paint => paint.id === this.choice.base)) this.choice.base = '';
    select.replaceChildren(new Option(t('oncar.base_blank'), ''),
      ...paints.map(paint => new Option(paint.title || t('extra.usage_untitled'), paint.id, false, paint.id === this.choice.base)));
  }

  render() {
    const body = this.body;
    if (!body) return;
    body.replaceChildren();
    if (this.error || !this.cars) {
      body.append(element('p', 'vg-extra-note' + (this.error ? ' error' : ''),
        this.error ? t('oncar.cars_failed', {detail: this.error}) : t('oncar.cars_loading')));
      return;
    }
    const choice = this.choice;
    const search = element('input', 'lo4-input');
    search.type = 'search';
    search.value = choice.search;
    search.placeholder = t('oncar.search');
    const cars = element('select', 'lo4-input');
    const bases = element('select', 'lo4-input');
    this.fillCars(cars);
    this.fillBases(bases);
    search.addEventListener('input', () => {
      this.touched = true;
      choice.search = search.value;
      this.fillCars(cars);
      this.fillBases(bases);
    });
    cars.addEventListener('change', () => { this.touched = true; choice.car = Number(cars.value); this.fillBases(bases); });
    bases.addEventListener('change', () => { choice.base = bases.value; });
    body.append(search, this.field(t('oncar.car'), cars), this.field(t('oncar.base'), bases, t('oncar.base_hint')));

    const faces = element('div', 'vg-oncar-faces');
    const check = (label, checked, apply) => {
      const box = element('input');
      box.type = 'checkbox';
      box.checked = checked;
      box.addEventListener('change', () => apply(box.checked));
      const row = element('label');
      row.append(box, ' ' + label);
      return row;
    };
    for (const name of SECTIONS) {
      faces.append(check(t('surface.' + name.toLowerCase()), choice.sections.includes(name), on => {
        choice.sections = SECTIONS.filter(item => item === name ? on : choice.sections.includes(item));
      }));
    }
    faces.append(check(t('oncar.mirror_right'), choice.mirror_right, on => { choice.mirror_right = on; }));
    body.append(faces);

    const numbers = element('div', 'vg-oncar-numbers');
    for (const [name, , min, max, step] of NUMBERS) {
      const input = element('input', 'lo4-input');
      Object.assign(input, {type: 'number', min, max, step, value: choice[name]});
      input.addEventListener('change', () => { choice[name] = Number(input.value) || 0; });
      numbers.append(this.field(t('oncar.' + name), input, t('oncar.' + name + '_hint')));
    }
    body.append(numbers);
    const show = element('button', 'lo4-button lo4-button-primary vg-oncar-show', t('oncar.show'));
    show.type = 'button';
    show.disabled = this.busy || !this.available;
    show.addEventListener('click', () => { void this.show(show); });
    body.append(show, element('p', 'vg-extra-note', t('oncar.note')));
  }

  async show(button) {
    // 数の欄を書いたままボタンを押したときも、その値を使う
    document.activeElement?.blur?.();
    const {car, base, search, ...options} = this.choice;
    this.busy = button.disabled = true;
    this.showStatus('oncar.opening', {});
    try {
      const result = await window.pywebview.api.show_group_on_car(this.groupId, car, base, options);
      if (result?.ok) this.showStatus('oncar.opened', {});
      else if (result?.reason === 'output-root') this.showStatus('extra.usage_open_output_root', {}, true);
      else if (['no-section', 'no-shapes', 'no-surfaces', 'no-base', 'no-car'].includes(result?.reason)) {
        this.showStatus('oncar.' + result.reason, {}, true);
      } else this.showStatus('extra.usage_open_failed', {detail: result?.detail || result?.reason || ''}, true);
    } catch (error) {
      this.showStatus('extra.usage_open_failed', {detail: String(error?.message || error)}, true);
    }
    this.busy = button.disabled = false;
  }
}
