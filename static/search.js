(function () {
  'use strict';

  var form = document.querySelector('.search-form');
  var input = document.getElementById('search-q');
  var resultsList = document.getElementById('search-results');
  var statusLine = document.getElementById('search-status');
  if (!form || !input || !resultsList || !statusLine) { return; }

  var index = [];

  function words(value) {
    return value.toLowerCase().split(/\s+/).filter(Boolean);
  }

  function score(entry, terms) {
    var title = (entry.title || '').toLowerCase();
    var description = (entry.description || '').toLowerCase();
    var body = (entry.text || '').toLowerCase();
    var url = (entry.url || '').toLowerCase();
    var combined = title + ' ' + description + ' ' + body + ' ' + url + ' ' + (entry.section || '').toLowerCase();
    var titleHits = 0;
    var otherHits = 0;
    var urlHits = 0;
    for (var i = 0; i < terms.length; i += 1) {
      var term = terms[i];
      if (combined.indexOf(term) === -1) { return 0; }
      if (title.indexOf(term) !== -1) { titleHits += 1; }
      if (description.indexOf(term) !== -1 || body.indexOf(term) !== -1) { otherHits += 1; }
      if (url.indexOf(term) !== -1) { urlHits += 1; }
    }
    if (titleHits) { return 1000 + (titleHits * 20) + otherHits + urlHits; }
    return otherHits + (urlHits * 5);
  }

  function clearResults() {
    while (resultsList.firstChild) { resultsList.removeChild(resultsList.firstChild); }
  }

  function addResult(entry) {
    var item = document.createElement('li');
    var link = document.createElement('a');
    var label = document.createElement('span');
    var section = document.createElement('small');
    var description = document.createElement('p');
    link.href = entry.url;
    label.textContent = entry.title;
    section.textContent = entry.section;
    description.textContent = entry.description;
    link.appendChild(label);
    link.appendChild(section);
    item.appendChild(link);
    item.appendChild(description);
    resultsList.appendChild(item);
  }

  function render() {
    var query = input.value.trim();
    clearResults();
    if (!query) {
      statusLine.textContent = 'Type words to search this site, or use the directory below.';
      return;
    }
    var terms = words(query);
    var matches = [];
    for (var i = 0; i < index.length; i += 1) {
      var entry = index[i];
      var value = score(entry, terms);
      if (value) { matches.push({ entry: entry, value: value }); }
    }
    matches.sort(function (a, b) {
      if (b.value !== a.value) { return b.value - a.value; }
      return a.entry.title.localeCompare(b.entry.title);
    });
    matches.slice(0, 20).forEach(function (match) { addResult(match.entry); });
    statusLine.textContent = matches.length ? matches.length + ' result' + (matches.length === 1 ? '' : 's') + ' for this site.' : 'No results - try the directory below';
  }

  function currentQuery() {
    try {
      return new URLSearchParams(window.location.search).get('q') || '';
    } catch (error) {
      return '';
    }
  }

  input.value = currentQuery();
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var query = input.value.trim();
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, '', query ? '/search/?q=' + encodeURIComponent(query) : '/search/');
    }
    render();
  });
  input.addEventListener('input', render);

  fetch('/search/index.json').then(function (response) {
    if (!response.ok) { throw new Error('search index unavailable'); }
    return response.json();
  }).then(function (data) {
    index = data.entries || [];
    render();
  }).catch(function () {
    statusLine.textContent = 'Search index did not load - use the directory below.';
  });
}());
