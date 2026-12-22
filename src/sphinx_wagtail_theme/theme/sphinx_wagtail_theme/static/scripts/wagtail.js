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
