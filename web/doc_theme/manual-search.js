const input = document.querySelector("#mkdocs-search-query");
const results = document.querySelector("#mkdocs-search-results");
const root = new URL(".", import.meta.url);
input.value = new URLSearchParams(location.search).get("q") || "";

/** Keep Scheme punctuation such as ! and ? and ignore the optional library prefix. */
function words(text) {
  return text.toLowerCase().replace(/\bsg:/g, "").split(/[\s()`'",.;]+/).filter(Boolean);
}

/** Rank complete identifiers and headings ahead of partial word matches. */
function rank(section, terms) {
  const title = words(section.title);
  const body = words(section.text);
  let score = 0;
  for (const term of terms) {
    if (title.includes(term)) score += 10;
    else if (body.includes(term)) score += 2;
    else if (body.some(word => word.startsWith(term))) score += 1;
    else return 0;
  }
  return score;
}

/** Link to each matching section and show the surrounding text. */
function showMatches(sections) {
  const terms = words(input.value);
  const matches = sections.map(section => ({section, score: rank(section, terms)}))
    .filter(match => match.score > 0)
    .sort((a, b) => b.score - a.score);
  results.replaceChildren();
  if (!terms.length) results.textContent = "Try sg:find, update! or batch writes.";
  else if (!matches.length) results.textContent = "No results found.";
  for (const {section} of matches) {
    const article = document.createElement("article");
    const heading = document.createElement("h3");
    const link = document.createElement("a");
    link.href = new URL(section.location, root);
    link.textContent = section.title;
    heading.append(link);
    const excerpt = document.createElement("p");
    const start = Math.max(0, section.text.toLowerCase().indexOf(terms[0]) - 60);
    excerpt.textContent = (start ? "…" : "") + section.text.slice(start, start + 220)
      + (section.text.length > start + 220 ? "…" : "");
    article.append(heading, excerpt);
    results.append(article);
  }
}

try {
  const response = await fetch(new URL("search/search_index.json", root));
  const {docs} = await response.json();
  // MkDocs also emits a full-page copy of each section.
  const sections = docs.filter(doc => doc.location.includes("#"));
  input.addEventListener("input", () => showMatches(sections));
  showMatches(sections);
} catch {
  results.textContent = "Search is unavailable. Browse the manual using the navigation links.";
}
