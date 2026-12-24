/**
 * Use Read the Docs' search instead of the built-in search, when it is available.
 *
 * https://docs.readthedocs.com/platform/stable/addons.html
 */
let hasReadTheDocsSearch = false;

document.addEventListener('readthedocs-addons-data-ready', (event) => {
  const data = event.detail?.data?.();
  hasReadTheDocsSearch = data?.addons?.search?.enabled !== false;
});

const isSearchButton = (event) =>
  Boolean(event.target.closest?.('.search-button__button'));

const isSearchShortcut = (event) =>
  (event.ctrlKey || event.metaKey) &&
  !event.shiftKey &&
  !event.altKey &&
  event.key?.toLowerCase() === 'k';

const interceptSearch = (isSearch) => (event) => {
  if (!hasReadTheDocsSearch || !isSearch(event)) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  document.dispatchEvent(new CustomEvent('readthedocs-search-show'));
};

// The parent theme also listens on the capture phase of `window`, and listeners run in
// the order they were added. Add these right away, as this script runs before the
// parent's, instead of waiting for the event from Read the Docs.
window.addEventListener('click', interceptSearch(isSearchButton), true);
window.addEventListener('keydown', interceptSearch(isSearchShortcut), true);

/**
 * Filter the pages in the main menu by title.
 */
const initMenuFilter = (menu) => {
  const input = menu.querySelector('.wagtail-menu-filter input');
  const status = menu.querySelector('.wagtail-menu-filter [role="status"]');
  const highlight = window.Highlight && new Highlight();
  if (highlight) CSS.highlights.set('wagtail-menu-filter', highlight);

  // Children first, so that parents can check whether any of them are visible.
  const items = [...menu.querySelectorAll('li')].reverse().map((item) => ({
    item,
    link: item.querySelector(':scope > a'),
    details: item.querySelector(':scope > details'),
  }));
  let isFiltering = false;
  let scrollTop = 0;

  const addHighlights = (link, query) => {
    const walker = document.createTreeWalker(link, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const start = node.data.toLowerCase().indexOf(query);
      if (start === -1 || start + query.length > node.length) continue;
      const range = new Range();
      range.setStart(node, start);
      range.setEnd(node, start + query.length);
      highlight.add(range);
    }
  };

  const update = () => {
    const query = input.value.trim().toLowerCase();
    // The parent theme moves the menu to a dialog on small screens.
    const scroller = menu.closest('.bd-sidebar-primary, dialog');
    const wasFiltering = isFiltering;
    isFiltering = Boolean(query);
    if (isFiltering && !wasFiltering) scrollTop = scroller?.scrollTop;
    highlight?.clear();

    let count = 0;
    items.forEach(({ item, link, details }) => {
      const isMatch = isFiltering && link.textContent.toLowerCase().includes(query);
      if (isMatch) {
        count += 1;
        if (highlight) addHighlights(link, query);
      }
      const hasMatch = Boolean(isFiltering && details?.querySelector('li:not([hidden])'));
      item.hidden = isFiltering && !isMatch && !hasMatch;
      if (!details) return;
      if (isFiltering) {
        details.dataset.open ??= details.open;
        details.open = hasMatch;
      } else if (wasFiltering) {
        details.open = details.dataset.open === 'true';
        delete details.dataset.open;
      }
      details.hidden = isFiltering && !hasMatch;
    });

    status.classList.toggle('visually-hidden', count > 0);
    status.textContent = '';
    if (isFiltering) {
      status.textContent = count ? `${input.placeholder}: ${count}` : status.dataset.empty;
    }
    if (scroller && isFiltering !== wasFiltering) {
      scroller.scrollTop = isFiltering ? 0 : scrollTop;
    }
  };

  input.addEventListener('input', update);
  input.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !input.value) return;
    // Clear the filter instead of closing the dialog.
    event.preventDefault();
    event.stopPropagation();
    input.value = '';
    update();
  });
  window.addEventListener(
    'keydown',
    (event) => {
      if (event.key !== '/' || !(event.ctrlKey || event.metaKey)) return;
      if (!input.checkVisibility({ visibilityProperty: true })) return;
      if (document.querySelector('#pst-search-dialog[open]')) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      input.select();
    },
    true,
  );
};

document.querySelectorAll('.bd-docs-nav:has(.wagtail-menu-filter)').forEach(initMenuFilter);

/**
 * Keep the current section in view in the page contents, as the page scrolls.
 */
const initPageContents = (nav) => {
  const update = () => {
    const link = nav.querySelector('a[aria-current]');
    // The parent theme moves the contents to a dialog on small screens.
    const sidebar = nav.closest('.bd-sidebar-secondary, dialog');
    if (!link || !sidebar) return;
    // On short screens, the whole sidebar scrolls.
    const scroller = getComputedStyle(nav).overflowY === 'auto' ? nav : sidebar;

    // Do not move the contents while they are in use, except to follow a link in them.
    const isInUse = sidebar.matches(':hover, :has(:focus-visible)');
    if (isInUse && link.hash !== window.location.hash) return;

    const linkBox = link.getBoundingClientRect();
    const box = scroller.getBoundingClientRect();
    const margin = isInUse ? 0 : box.height / 4;
    const above = linkBox.top - (box.top + margin);
    const below = linkBox.bottom - (box.bottom - margin);
    if (above < 0) scroller.scrollTop += above;
    else if (below > 0) scroller.scrollTop += below;
  };

  new MutationObserver(update).observe(nav, {
    attributeFilter: ['aria-current'],
    subtree: true,
  });
};

document.querySelectorAll('#pst-page-toc-nav').forEach(initPageContents);

/**
 * Copy the Markdown version of the page, its URL, or a prompt.
 */
const fetchText = async (url) => {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return response.text();
};

const copyText = async (url) => {
  if (!window.ClipboardItem) {
    await navigator.clipboard.writeText(await fetchText(url));
    return;
  }
  // Safari only allows copying right after a click, so pass a promise for the text.
  const text = fetchText(url).then((data) => new Blob([data], { type: 'text/plain' }));
  await navigator.clipboard.write([new ClipboardItem({ 'text/plain': text })]);
};

const initCopyPage = (container) => {
  const label = container.querySelector('.wagtail-copy-page__label');
  const status = container.querySelector('[role="status"]');
  const labelText = label.textContent;
  let timeout;

  const showMessage = (message) => {
    clearTimeout(timeout);
    // Avoid a layout shift.
    label.style.minWidth ||= `${label.getBoundingClientRect().width}px`;
    label.textContent = message;
    status.textContent = message;
    timeout = setTimeout(() => {
      label.textContent = labelText;
      status.textContent = '';
    }, 2000);
  };

  container.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-copy-text], [data-copy-url]');
    if (!button) return;
    const { copyText: textUrl, copyUrl } = button.dataset;
    try {
      if (textUrl) await copyText(textUrl);
      else await navigator.clipboard.writeText(new URL(copyUrl, window.location.href).href);
      showMessage(container.dataset.copied);
    } catch (error) {
      console.error(error);
      showMessage(container.dataset.failed);
    }
  });
};

document.querySelectorAll('.wagtail-copy-page').forEach(initCopyPage);

/**
 * Show which color mode is selected. The parent theme sets it on the root element.
 */
const modeButtons = document.querySelectorAll('.theme-change-button');
const updateModeButtons = () => {
  modeButtons.forEach((button) => {
    const isSelected = button.dataset.mode === document.documentElement.dataset.mode;
    button.setAttribute('aria-pressed', isSelected);
  });
};
updateModeButtons();
new MutationObserver(updateModeButtons).observe(document.documentElement, {
  attributeFilter: ['data-mode'],
});
