/**
 * Search with Pagefind instead of Sphinx's own search. Everything that searches calls
 * `Search.performSearch`: the search page, and the dialog of the parent theme.
 *
 * If Pagefind is not available, for example when viewing the docs without a web server,
 * this falls back to Sphinx.
 */
(() => {
  if (typeof Search === 'undefined') return;

  const MAX_RESULTS = DOCUMENTATION_OPTIONS.search_as_you_type ? 10 : 50;
  const MAX_EXACT_MATCHES = 5;
  const MAX_SECTIONS = 3;
  // Words with both a British and an American spelling, such as `customise`.
  const SPELLING = /\b([a-z]{3,}i)([sz])(e[drs]?|ers|ing|ations?)\b/gi;
  const TYPES = ['class', 'function', 'exception', 'module', 'section'];
  const RANKING = {
    termSimilarity: 2,
    pageLength: 0.2,
    termFrequency: 0.6,
    // Pages have a title, and objects have a name. Names count for less, as objects would
    // otherwise rank above the page about a topic. Exact names are looked up separately.
    metaWeights: {
      title: 5,
      name: 1,
      object: 0.05,
      aliases: 0.1,
      url: 0,
      kind: 0,
      type: 0,
      location: 0,
      // Pagefind adds these for the first image of a page.
      image: 0,
      image_alt: 0,
    },
  };

  const root = document.documentElement.dataset.content_root;
  const performSphinxSearch = Search.performSearch;
  let pagefind;
  let attempts = 0;
  let sphinxIndex;

  const loadPagefind = async () => {
    const url = new URL(`${root}_pagefind/pagefind.js`, window.location.href);
    // Browsers do not load a module again if it failed, unless the URL is different.
    if (attempts) url.search = `?retry=${attempts}`;
    attempts += 1;
    const module = await import(url);
    await module.options({ ranking: RANKING });
    await module.init();
    return { module, ...(await getVocabulary(module)) };
  };

  /** Sphinx waits for its index before it shows results. */
  const loadSphinxIndex = () => {
    if (Search.hasIndex() || sphinxIndex) return;
    sphinxIndex = createElement('script', { src: `${root}searchindex.js` });
    sphinxIndex.addEventListener('error', () => {
      // Try again with the next search.
      sphinxIndex.remove();
      sphinxIndex = undefined;
    });
    document.body.append(sphinxIndex);
  };

  const createElement = (tag, properties, ...children) => {
    const element = Object.assign(document.createElement(tag), properties);
    element.append(...children);
    return element;
  };

  const createLink = (url, text) => {
    const link = createElement('a', { textContent: text });
    // The parent theme also adds the root, unless the URL already starts with it.
    link.setAttribute('href', root + url);
    return link;
  };

  const createResult = ({ meta, excerpt, sub_results: sections }) => {
    const item = createElement('li', {}, createLink(meta.url, meta.object || meta.title));
    if (meta.location) {
      item.append(
        createElement('p', { className: 'wagtail-search-location', textContent: meta.location }),
      );
    }
    // Pagefind escapes everything in the excerpt except for its own <mark> tags.
    const context = createElement('p', { className: 'context', innerHTML: excerpt });
    // Objects without a description have their name as the content instead.
    if (context.textContent.replace(/\.$/, '') !== meta.name) item.append(context);
    const links = sections
      .filter(({ url }) => url.includes('#') && !meta.object)
      .slice(0, MAX_SECTIONS)
      .map(({ url, title }) =>
        createElement('li', {}, createLink(meta.url + url.slice(url.indexOf('#')), title)),
      );
    if (links.length) {
      item.append(createElement('ul', { className: 'wagtail-search-sections' }, ...links));
    }
    return item;
  };

  /** Return values to sort by, from the most to the least important. */
  const getOrder = ({ meta }, query) => [
    [meta.title || meta.name, meta.object].some((name) => name?.toLowerCase() === query.toLowerCase()) ? 0 : 1,
    // Names are matched regardless of case, but `Page` is not the same as `page`.
    query !== query.toLowerCase() && !(meta.object || meta.title).endsWith(query) ? 1 : 0,
    meta.kind === 'page' ? 0 : (TYPES.indexOf(meta.type) + 1 || TYPES.length + 1),
    // Pages about a topic in general are higher up than those about a part of it.
    meta.url.replace(/(index\.html)?(#.*)?$/, '').split('/').length,
  ];

  const compare = (a, b) => {
    const index = a.findIndex((value, i) => value !== b[i]);
    return index < 0 ? 0 : a[index] - b[index];
  };

  /** Return groups of names to look up, from the best to the worst match. */
  const findNames = (names, query) => {
    if (names.includes(query)) {
      // Also match `WAGTAIL_SITE_NAME` with `site_name`.
      const isPart = (name) => /^\w+$/.test(name) && name.endsWith(`_${query}`);
      return query.includes('_') ? [query, ...names.filter(isPart)] : [query];
    }
    if (/^[\w.]+$/.test(query)) {
      const parts = query.split('.');
      const last = parts.pop();
      if (parts.length) {
        // Match `Page.copy` with `wagtail.models.AbstractPage.copy`.
        const parent = parts.join('.');
        const members = names.filter((name) => name.endsWith(`.${last}`));
        const matches = members.filter((name) =>
          name.slice(0, -last.length - 1).endsWith(parent),
        );
        if (matches.length) return matches;
        // Members can be documented on a parent class only. This is not a member if it is
        // the path of a module, such as `wagtail.admin.panels`.
        const isModule = names.some((name) => name.startsWith(`${query}.`));
        if (members.length && !isModule) return members;
      }
      if (query.includes('_')) {
        return names.filter(
          (name) =>
            /^\w+$/.test(name) && (name.startsWith(query) || name.endsWith(`_${query}`)),
        );
      }
    }
    // Complete the title of a page while typing, such as `snipp`.
    return query.length > 2 && !/\s/.test(query)
      ? names.filter((name) => name.startsWith(query) && /^[a-z]+$/.test(name))
      : [];
  };

  const findNamedEntries = async (module, names, query) => {
    const text = query.replace(/\(\)$/, '').replace(/^["'`]|["'`]$/g, '');
    const matches = findNames(names, text.toLowerCase());
    if (!matches.length) return [];
    const { results } = await module.search(null, {
      filters: { name: { any: matches.slice(0, 20) } },
    });
    const entries = await load(results);
    const isWord = /^[a-z]+$/.test(text) && !query.endsWith('()');
    const isComplete = matches.includes(text.toLowerCase());
    return entries
      .filter(({ item }) => {
        const { kind, type } = item.meta;
        // Attributes and such are often named after a common word, like `page`. Rank
        // those like any other result, unless it is clear that this is about code.
        if (!isComplete && !/[_.]/.test(text)) return kind === 'page';
        return !isWord || kind === 'page' || type === 'class';
      })
      .map((entry) => ({ ...entry, order: getOrder(entry.item, text) }))
      .sort((a, b) => compare(a.order, b.order))
      .slice(0, MAX_EXACT_MATCHES);
  };

  /** Load results, and skip those that fail. */
  const load = async (results) => {
    const items = await Promise.allSettled(results.map((result) => result.data()));
    return results
      .map(({ id }, i) => ({ id, item: items[i].value }))
      .filter(({ item }) => item);
  };

  /** Return the number of edits between words, where swapping two letters is one edit. */
  const getDistance = (a, b, max) => {
    if (Math.abs(a.length - b.length) > max) return max + 1;
    let beforePrevious = [];
    let previous = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i += 1) {
      const row = [i];
      for (let j = 1; j <= b.length; j += 1) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        row[j] = Math.min(row[j - 1] + 1, previous[j] + 1, previous[j - 1] + cost);
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
          row[j] = Math.min(row[j], beforePrevious[j - 2] + 1);
        }
      }
      if (Math.min(...row) > max) return max + 1;
      [beforePrevious, previous] = [previous, row];
    }
    return previous[b.length];
  };

  const stem = (word) => new Stemmer().stemWord(word.toLowerCase());

  /** Return the most likely word in titles and names of objects for an unknown word. */
  const findWord = (word, words) => {
    const lower = word.toLowerCase();
    // Complete words while typing, as Pagefind does not find `accessibility` with
    // `accessib`. Names such as `construct_main_menu` are completed in `findNames`.
    const [longer] = [...words]
      .filter(([candidate]) => /^[a-z]+$/.test(candidate) && candidate.startsWith(lower))
      .sort((a, b) => b[1] - a[1]);
    if (longer) return longer[0];

    const max = word.length > 7 ? 2 : 1;
    let best = { distance: max + 1 };
    for (const [candidate, count] of words) {
      if (candidate.startsWith(lower)) return word;
      const distance = getDistance(lower, candidate, max);
      if (
        distance < best.distance ||
        (distance === best.distance && distance <= max && count > best.count)
      ) {
        best = { candidate, distance, count };
      }
    }
    return best.candidate || word;
  };

  /** Return the matched words in results, and their stems. */
  const getKnownWords = (entries) => {
    const found = entries.flatMap(({ item: { meta, excerpt } }) => [
      ...(excerpt.match(/<mark>.*?<\/mark>/g) || []),
      ...[meta.title, meta.object, meta.aliases].filter(Boolean),
    ]);
    const text = found.join(' ');
    // Pagefind also matches the parts of names, such as `HomePage` and `main_menu`.
    const parts = text.replace(/_|(?<=[a-z])(?=[A-Z])/g, ' ');
    // It also ignores punctuation, so `multisite` matches `multi-site`.
    const joined = text.replace(/<\/?mark>/g, ' ').replace(/[^\w\s]/g, '');
    const known = `${text} ${parts} ${joined}`.toLowerCase().match(/\w+/g) || [];
    return new Set(known.flatMap((word) => [word, stem(word)]));
  };

  /**
   * Return what a word matches on its own, as the excerpts of results for a longer query may
   * not include all of its words.
   */
  const getMatches = async (module, word) => {
    const { results } = await module.search(word);
    return getKnownWords(await load(results.slice(0, 5)));
  };

  /** Correct misspelled and incomplete words, unless they are in the docs. */
  const correct = async (module, query, words, entries) => {
    const known = getKnownWords(entries);
    const isIn = (word, found) => found.has(word.toLowerCase()) || found.has(stem(word));
    const unknown = (query.match(/\w{4,}/g) || []).filter(
      (word) => !/^\d/.test(word) && !isIn(word, known),
    );
    const matches = await Promise.all(unknown.map((word) => getMatches(module, word)));
    const misspelled = new Set(unknown.filter((word, i) => !isIn(word, matches[i])));
    return query.replace(/\w{4,}/g, (word) =>
      misspelled.has(word) ? findWord(word, words) : word,
    );
  };

  /**
   * Leave out words that are not in the docs. Pagefind matches the start of these instead,
   * such as `as` for `asdf`.
   */
  const removeUnknownWords = async (module, query, entries) => {
    if (isPhrase(query)) return query;
    const known = getKnownWords(entries);
    const isKnown = async (text) => {
      const word = text.toLowerCase().replace(/^\W+|\W+$/g, '');
      // Leave names in code and words in other scripts alone.
      if (!/^[a-z]{3,}$/.test(word) || isStopword(word)) return true;
      if (known.has(word) || known.has(stem(word))) return true;
      const matches = [...(await getMatches(module, word))];
      return matches.some((match) => match.includes(word) || match === stem(word));
    };
    const words = query.split(/\s+/);
    const areKnown = await Promise.all(words.map(isKnown));
    return areKnown.every(Boolean) ? query : words.filter((_word, i) => areKnown[i]).join(' ');
  };

  /** Use the spelling of the docs for words such as `customise` and `customize`. */
  const matchSpelling = (query, stems) =>
    query.replace(SPELLING, (word, start, letter, end) => {
      const other = `${start}${letter.toLowerCase() === 's' ? 'z' : 's'}${end}`;
      return !stems.has(stem(word)) && stems.has(stem(other)) ? other : word;
    });

  const isPhrase = (query) => /^".*"$/.test(query);

  const isStopword = (word) => new Set(stopwords).has(word.toLowerCase());

  /** Leave out words such as `how` and `the`, as Pagefind only finds pages with all words. */
  const removeStopwords = (query) => {
    if (isPhrase(query)) return query;
    const words = query.split(/\s+/).filter((word) => !isStopword(word));
    return words.join(' ') || query;
  };

  const getVocabulary = async (module) => {
    const filters = await module.filters();
    const names = Object.keys(filters.name || {});
    const words = new Map();
    for (const word of names.flatMap((name) => name.match(/\w{4,}/g) || [])) {
      words.set(word, (words.get(word) || 0) + 1);
    }
    const stems = new Set([...words.keys()].map(stem));
    // The words in headings, and the number of pages with each.
    for (const [word, count] of Object.entries(filters.word || {})) {
      words.set(word, (words.get(word) || 0) + count);
    }
    return { names, words, stems };
  };

  /** Pagefind does not rank phrases. Sort them like the results for the same words. */
  const searchPhrase = async (module, query) => {
    const [phrase, ranked] = await Promise.all([
      module.search(query),
      module.search(removeStopwords(query.slice(1, -1))),
    ]);
    const ranks = new Map(ranked.results.map(({ id }, i) => [id, i]));
    const getRank = ({ id }) => ranks.get(id) ?? ranks.size;
    return { results: [...phrase.results].sort((a, b) => getRank(a) - getRank(b)) };
  };

  const searchOnce = async (module, query, names) => {
    const [{ results }, named] = await Promise.all([
      isPhrase(query) ? searchPhrase(module, query) : module.search(removeStopwords(query)),
      findNamedEntries(module, names, query),
    ]);
    const ids = new Set(named.map(({ id }) => id));
    const others = results.filter(({ id }) => !ids.has(id));
    const count = named.length + others.length;
    const entries = [...named, ...(await load(others.slice(0, MAX_RESULTS - named.length)))];
    if (count && !entries.length) throw new Error('The results failed to load.');
    return { query, count, entries };
  };

  const search = async (text) => {
    pagefind ??= loadPagefind().catch((error) => {
      // Try again with the next search.
      pagefind = undefined;
      throw error;
    });
    const { module, names, words, stems } = await pagefind;
    const query = matchSpelling(text.trim(), stems);
    let response = await searchOnce(module, query, names);
    const corrected = await correct(module, query, words, response.entries);
    if (corrected !== query) {
      const other = await searchOnce(module, corrected, names);
      if (other.count) response = { ...other, isCorrected: true };
    }
    const known = await removeUnknownWords(module, response.query, response.entries);
    if (known === response.query) return response;
    if (known.split(/\s+/).every((word) => !word || isStopword(word))) {
      return { query, count: 0, entries: [] };
    }
    return { ...(await searchOnce(module, known, names)), isCorrected: true };
  };

  Search.performSearch = async (query) => {
    const container = document.getElementById('search-results');
    const title = createElement('h2', { textContent: _('Searching') });
    const status = createElement('p', { className: 'search-summary' });
    status.setAttribute('role', 'status');
    container.replaceChildren(title, status);

    let response;
    try {
      response = await search(query);
    } catch (error) {
      console.warn('Pagefind is not available, using the search of Sphinx.', error);
    }
    // The parent theme replaces the container when the query changes.
    if (!container.isConnected || !container.contains(title)) return;
    if (!response) {
      container.replaceChildren();
      performSphinxSearch(query);
      loadSphinxIndex();
      return;
    }

    const { count, entries, isCorrected } = response;
    title.textContent = _('Search Results');
    status.textContent = count
      ? Documentation.ngettext(
          'Search finished, found one page matching the search query.',
          'Search finished, found ${resultCount} pages matching the search query.',
          count,
        ).replace('${resultCount}', count)
      : _(
          "Your search did not match any documents. Please make sure that all words are spelled correctly and that you've selected enough categories.",
        );
    if (isCorrected) {
      status.prepend(`${_('Showing results for')} “${response.query}”. `);
    }
    // Not any earlier, as the parent theme only corrects the links in the first list that
    // it finds. That has to be the list of Sphinx if Pagefind is not available.
    const results = entries.map(({ item }) => createResult(item));
    const list = createElement('ul', { className: 'search' }, ...results);
    list.setAttribute('role', 'list');
    container.append(list);
  };
})();
