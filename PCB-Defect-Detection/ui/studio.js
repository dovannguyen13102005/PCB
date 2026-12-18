export default function studio({parentElement: root, data, setTriggerValue}) {
  const $ = selector => root.querySelector(selector);
  const el = (tag, text = '') => {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  };
  const app = $('.studio');
  // Appearance is entirely local. Never submit an action to the model on a theme change.
  const html = document.documentElement;
  const themeKey = 'pcb-vision:theme';
  const systemDark = matchMedia('(prefers-color-scheme: dark)');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const choices = root.querySelectorAll('[data-theme-choice]');
  const validTheme = value => value === 'light' || value === 'dark';
  let preferred;
  try { preferred = localStorage.getItem(themeKey); }
  catch { preferred = html.dataset.pcbTheme; }
  const currentTheme = () => validTheme(preferred) ? preferred : systemDark.matches ? 'dark' : 'light';
  const paint = () => {
    const theme = currentTheme();
    app.dataset.theme = theme;
    if (html.dataset.pcbTheme !== theme) html.dataset.pcbTheme = theme;
    for (const control of choices) {
      control.setAttribute('aria-pressed', control.dataset.themeChoice === theme);
    }
  };
  const followSystem = () => { if (!validTheme(preferred)) paint(); };
  const syncTab = event => {
    if (event.key !== themeKey && event.key !== null) return;
    preferred = event.newValue;
    paint();
  };
  paint();
  systemDark.addEventListener('change', followSystem);
  window.addEventListener('storage', syncTab);
  for (const button of choices) {
    button.onclick = () => {
      preferred = button.dataset.themeChoice;
      try { localStorage.setItem(themeKey, preferred); } catch { /* In-memory choice still works. */ }
      if (app.dataset.theme === preferred) return;
      if (!document.startViewTransition || reducedMotion.matches || html.hasAttribute('data-pcb-reveal')) {
        paint();
        return;
      }
      const box = button.getBoundingClientRect();
      html.style.setProperty('--pcb-origin', (box.x + box.width / 2) + 'px ' + (box.y + box.height / 2) + 'px');
      html.setAttribute('data-pcb-reveal', '');
      const reveal = document.startViewTransition(paint);
      reveal.finished.finally(() => {
        html.removeAttribute('data-pcb-reveal');
        html.style.removeProperty('--pcb-origin');
      });
    };
  }
  if (!$('.etch svg')) {
    const etching = $('.brand svg').cloneNode(true);
    const mark = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    mark.append(...etching.children);
    mark.setAttribute('transform', 'translate(18 18) scale(.77 .493) rotate(45) translate(-18 -18)');
    etching.append(mark);
    $('.etch').append(etching);
  }
  const input = () => document.querySelector('.st-key-source input[type=file]');
  const drop = $('#drop');
  const slider = $('#conf');
  const current = {...data.settings};
  const send = (kind, sample = null) => setTriggerValue('action', {kind, sample, settings: current});

  // Streamlit retains ownership of file transfer, limits and session cleanup.
  const uploadError = text => {
    $('#upload-error').hidden = !text;
    $('#upload-error').textContent = text;
  };
  const rejectInvalid = event => {
    const file = event.target.files[0];
    if (!file) return;
    let error = '';
    if (!/\.(png|jpe?g)$/i.test(file.name)) error = 'Vui lòng chọn một ảnh JPG, JPEG hoặc PNG.';
    if (file.size > data.maxUpload * 1024 ** 2) error = 'Tệp quá lớn. Dung lượng tối đa là ' + data.maxUpload + ' MB.';
    uploadError(error);
    if (error) {
      event.stopPropagation();
      event.target.value = '';
    }
  };
  const picker = input();
  picker?.addEventListener('change', rejectInvalid, true);
  const choose = () => {
    if (!picker) return uploadError('Chưa kết nối được với bộ tải ảnh. Vui lòng tải lại trang.');
    picker.value = '';
    picker.click();
  };
  drop.onclick = $('#replace').onclick = choose;
  drop.onpointermove = e => {
    if (reducedMotion.matches || e.pointerType !== 'mouse') return;
    const box = drop.getBoundingClientRect();
    drop.style.setProperty('--x', e.clientX - box.left + 'px');
    drop.style.setProperty('--y', e.clientY - box.top + 'px');
  };
  drop.ondragover = e => {
    e.preventDefault();
    drop.classList.add('over');
    e.dataTransfer.dropEffect = 'copy';
  };
  drop.ondragleave = e => {
    if (!drop.contains(e.relatedTarget)) drop.classList.remove('over');
  };
  drop.ondrop = e => {
    e.preventDefault();
    drop.classList.remove('over');
    const files = e.dataTransfer.files;
    if (files.length !== 1 || !/\.(png|jpe?g)$/i.test(files[0].name)) {
      return uploadError('Chọn một ảnh JPG, JPEG hoặc PNG mỗi lần kiểm tra.');
    }
    if (!picker) return uploadError('Hãy tải lại trang để kết nối với bộ tải ảnh.');
    picker.files = files;
    picker.dispatchEvent(new Event('change', {bubbles: true}));
  };

  const displayScore = () => {
    const value = (current.conf / 100).toFixed(2);
    $('#score').textContent = value;
    slider.setAttribute('aria-valuetext', value);
    slider.style.setProperty('--fill', (current.conf - 5) / 95 * 100 + '%');
  };
  if (!$('#overlap').options.length) {
    for (let i = 0; i <= 40; i += 5) $('#overlap').add(new Option(i + '%', i));
  }
  const sync = () => {
    $('#tiled').setAttribute('aria-pressed', current.tiled);
    $('#whole').setAttribute('aria-pressed', !current.tiled);
    $('.extra').hidden = !current.tiled;
    $('#size').value = current.size;
    $('#overlap').value = current.overlap;
    slider.value = current.conf;
    displayScore();
  };
  sync();
  const configure = patch => {
    Object.assign(current, patch);
    sync();
    send('configure');
  };
  $('#whole').onclick = () => configure({tiled: false});
  $('#tiled').onclick = () => configure({tiled: true});
  slider.oninput = () => {
    current.conf = Number(slider.value);
    displayScore();
  };
  slider.onchange = () => send('configure');
  $('#size').onchange = e => configure({size: Number(e.target.value)});
  $('#overlap').onchange = e => configure({overlap: Number(e.target.value)});
  $('#reset').onclick = () => {
    if (!reducedMotion.matches) $('#reset svg').animate([{transform:'rotate(-360deg)'},{transform:'none'}], {duration:450,easing:'ease-out'});
    configure(data.defaults);
  };

  const file = data.file;
  const switching = app.classList.contains('loaded') !== Boolean(file);
  app.classList.toggle('loaded', Boolean(file));
  app.classList.toggle('analyzed', Boolean(file?.done));
  $('#edit').hidden = !file?.done;
  const toggleSettings = expanded => {
    $('#edit').setAttribute('aria-expanded', expanded);
    $('#config').hidden = Boolean(file?.done) && !expanded;
  };
  toggleSettings(false);
  $('#edit').onclick = () => toggleSettings($('#config').hidden);
  if (switching) app.scrollIntoView({block:'start',behavior:'instant'});
  drop.hidden = !!file;
  $('.file').hidden = !file;
  $('.status').classList.toggle('missing', !data.ready);
  $('.status span').textContent = data.ready ? 'Sẵn sàng' : 'Thiếu mô hình';
  $('.status').title = $('.status span').textContent;
  $('#classes span').textContent = data.library.length + ' loại lỗi';
  $('#weights span').textContent = data.weights;
  $('#remove').onclick = () => send('clear');
  $('#run').onclick = () => send('run');
  $('#home').onclick = () => {
    const target = file ? $('#run') : drop;
    target.scrollIntoView({block:'center', behavior: reducedMotion.matches ? 'instant' : 'smooth'});
    target.focus({preventScroll:true});
  };
  uploadError(data.error);
  if (file) {
    $('#kind').textContent = file.sample ? 'Ảnh mẫu DsPCBSD+' : 'Ảnh đã tải lên';
    $('#name').textContent = $('#name').title = file.name;
    $('#meta').textContent = file.meta;
    $('#thumb').src = file.thumb;
    $('.file-thumb').hidden = !file.thumb;
    $('#notice').textContent = file.done
      ? (current.tiled ? 'Chia vùng · ' + current.size + ' px · ' + current.overlap + '%' : 'Toàn ảnh') +
        ' · Ngưỡng ' + (current.conf / 100).toFixed(2)
      : file.notice;
    $('#notice').classList.toggle('error', !!file.error);
    $('#run').disabled = !!file.error || !data.ready;
    $('#run span').textContent = file.done ? 'Kiểm tra lại' : 'Chạy phát hiện lỗi';
  } else {
    for (const [selector, theme] of [['#macro','dark'], ['#daylight','light']]) {
      const photo = $(selector);
      photo.fetchPriority = theme === currentTheme() ? 'high' : 'low';
      if (photo.getAttribute('src') !== data.hero[theme]) photo.src = data.hero[theme];
    }
    $('.examples').hidden = !data.samples.length;
    if (!$('.sample')) {
      data.samples.forEach((s, i) => {
        const card = $('#sample').content.firstElementChild.cloneNode(true);
        card.style.setProperty('--order', i);
        card.querySelector('img').src = s.image;
        card.querySelector('.index').textContent = 'Mẫu ' + String(i + 1).padStart(2,'0');
        card.querySelector('strong').textContent = s.title;
        card.title = s.name + ' · ' + s.classes.join(', ');
        card.dataset.sample = s.id;
        $('.samples').append(card);
      });
    }
    root.querySelectorAll('.sample').forEach(card => {
      card.disabled = !data.ready;
      card.onclick = () => send('sample', card.dataset.sample);
    });
  }

  const log = $('#log');
  log.replaceChildren();
  const note = el('p', data.history.length
    ? 'Tối đa 12 lần kiểm tra gần nhất trong phiên này.'
    : 'Chưa có kết quả trong phiên này. Tải ảnh hoặc chọn một mẫu để bắt đầu kiểm tra.');
  note.className = 'note';
  log.append(note);
  for (const item of data.history) {
    const entry = el('article'), details = el('div');
    details.append(el('h3',item.name),el('p',[item.time,item.resolution,item.mode].join(' · ')),
      el('p','Ngưỡng ' + item.confidence.toFixed(2) + ' · ' + item.elapsed.toFixed(2) + ' s'));
    entry.append(details,el('strong',item.total + ' lỗi'));
    log.append(entry);
  }
  const library = $('#library');
  library.replaceChildren();
  for (const item of data.library) {
    const entry = el('article'), details = el('div'), title = el('h3',item.name);
    title.prepend(el('span',item.code));
    details.append(title,el('p',item.desc));
    // Only the static diagrams generated from the server's hardcoded library are HTML.
    entry.insertAdjacentHTML('afterbegin',item.diagram);
    entry.append(details);
    library.append(entry);
  }
  const modal = $('dialog');
  const titles = {log:'Lịch sử kiểm tra', library:'Thư viện lỗi PCB', help:'Hướng dẫn kiểm tra', modes:'Chế độ nhận diện', threshold:'Ngưỡng tin cậy'};
  root.querySelectorAll('[data-open]').forEach(btn => {
    btn.onclick = () => {
      const id = btn.dataset.open;
      $('#modal-title').textContent = titles[id];
      root.querySelectorAll('.content section').forEach(node => node.hidden = node.id !== id);
      modal.showModal();
      $('.content').scrollTop = 0;
    };
  });
  $('#close').onclick = () => modal.close();
  modal.onclick = event => {
    if (event.target !== modal) return;
    const rect = modal.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) modal.close();
  };
  return () => {
    picker?.removeEventListener('change', rejectInvalid, true);
    systemDark.removeEventListener('change', followSystem);
    window.removeEventListener('storage', syncTab);
  };
}
