/* Optional enhancements. All content and navigation work without JavaScript. */
(() => {
  const isJapanese = document.documentElement.lang === 'ja';
  const searchPanel = document.querySelector('[data-search-panel]');
  const search = document.getElementById('item-search');
  const items = [...document.querySelectorAll('[data-item]')];
  const groups = [...document.querySelectorAll('[data-category]')];
  const normalize = (value) => value.normalize('NFKC').toLocaleLowerCase().replace(/\s+/g, ' ').trim();
  const searchableItems = items.map((item) => ({ item, text: normalize(item.textContent) }));

  function filterItems() {
    if (!search) return;
    const words = normalize(search.value).split(' ').filter(Boolean);
    let count = 0;
    searchableItems.forEach(({ item, text }) => {
      const visible = words.every((word) => text.includes(word));
      item.hidden = !visible;
      if (visible) count += 1;
    });
    groups.forEach((group) => {
      group.hidden = ![...group.querySelectorAll('[data-item]')].some((item) => !item.hidden);
      const advanced = group.querySelector('.advanced-items');
      if (advanced) {
        advanced.hidden = ![...advanced.querySelectorAll('[data-item]')].some((item) => !item.hidden);
        if (words.length && !advanced.hidden) advanced.open = true;
      }
    });
    document.querySelector('[data-search-status]').textContent = isJapanese
      ? `${items.length}件中 ${count}件を表示`
      : `Showing ${count} of ${items.length} items`;
    document.querySelector('[data-empty-search]').hidden = count !== 0;
  }

  function revealHash() {
    let id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch { return; }
    if (!id) return;
    const target = document.getElementById(id);
    if (!target) return;
    // Incoming item links must also work after filtering, including advanced items.
    if (search && target.matches('[data-item]')) {
      search.value = '';
      filterItems();
      target.querySelector('.item-details')?.setAttribute('open', '');
    }
    for (let parent = target.parentElement; parent; parent = parent.parentElement) {
      if (parent instanceof HTMLDetailsElement) parent.open = true;
    }
    requestAnimationFrame(() => target.scrollIntoView({ block: 'start' }));
  }

  if (searchPanel && search) {
    searchPanel.hidden = false;
    search.addEventListener('input', filterItems);
    document.querySelector('[data-clear-search]').addEventListener('click', () => {
      search.value = '';
      filterItems();
      search.focus();
    });
    filterItems();
  }

  // Matching page IDs are shared by both languages, so keep the current section.
  document.querySelectorAll('.lang a').forEach((link) => {
    link.addEventListener('click', () => {
      if (location.hash) link.hash = location.hash;
    });
  });
  window.addEventListener('hashchange', revealHash);
  revealHash();
})();
