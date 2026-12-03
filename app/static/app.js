const form = document.getElementById('audit-form');
const loading = document.getElementById('loading');
const errorBox = document.getElementById('error');
const results = document.getElementById('results');

form.addEventListener('submit', async (event) => {
  event.preventDefault();

  const button = document.getElementById('submit');
  const urlInput = document.getElementById('url');
  const pagesInput = document.getElementById('pages');
  const depthInput = document.getElementById('depth');

  button.disabled = true;
  button.textContent = 'Analyzing…';
  loading.classList.remove('hidden');
  errorBox.classList.add('hidden');
  errorBox.textContent = '';
  results.classList.add('hidden');

  const payload = {
    url: urlInput.value.trim(),
    max_pages: Number(pagesInput.value),
    timeout_seconds: 8,
    max_depth: Number(depthInput.value),
  };

  try {
    const response = await fetch('/api/audit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    let data;
    try {
      data = await response.json();
    } catch (jsonError) {
      throw new Error(`The server returned an unreadable response (HTTP ${response.status}).`);
    }

    if (!response.ok) {
      const detail = typeof data.detail === 'string'
        ? data.detail
        : Array.isArray(data.detail)
          ? data.detail.map((item) => item.msg || 'Invalid request').join('; ')
          : `The audit could not be completed (HTTP ${response.status}).`;
      throw new Error(detail);
    }

    if (!data || !Array.isArray(data.metrics) || !Array.isArray(data.recommendations)) {
      throw new Error('The server returned incomplete audit data.');
    }

    render(data);
  } catch (error) {
    const message = error instanceof Error
      ? error.message
      : 'An unexpected browser error prevented the audit.';
    errorBox.textContent = message;
    errorBox.classList.remove('hidden');
  } finally {
    loading.classList.add('hidden');
    button.disabled = false;
    button.textContent = 'Analyze Website';
  }
});

function escapeHtml(value) {
  const div = document.createElement('div');
  div.textContent = value == null ? '' : String(value);
  return div.innerHTML;
}

function render(data) {
  results.classList.remove('hidden');
  document.getElementById('score').textContent = String(Math.round(data.overall_score));
  document.getElementById('score-label').textContent = data.overall_score >= 80
    ? 'Strong foundation'
    : data.overall_score >= 60
      ? 'Good with clear gaps'
      : 'Needs improvement';

  const uniquePages = data.crawl.unique_crawled_urls ?? data.crawl.crawled_pages;
  const uniqueDestinations = data.crawl.unique_internal_destinations ?? data.crawl.discovered_links;
  const brokenMetric = data.metrics.find((metric) => metric.name === 'Broken Internal Links');
  const rateLimited = brokenMetric?.findings?.filter((finding) => finding.classification === 'rate_limited').length ?? 0;
  const restricted = brokenMetric?.findings?.filter((finding) => finding.classification === 'restricted_access').length ?? 0;
  document.getElementById('crawl-summary').textContent =
    `${uniquePages} unique pages crawled · ${uniqueDestinations} unique internal destinations · ${data.crawl.failed_requests} failed requests · ${rateLimited} rate-limited · ${restricted} access-restricted · JavaScript execution unavailable · depth limit ${data.crawl.max_depth}`;
  document.getElementById('ai-status').textContent = data.ai_status === 'gemini'
    ? 'Gemini recommendations'
    : 'Deterministic fallback recommendations';

  const ring = document.getElementById('score-ring');
  ring.style.borderColor = data.overall_score >= 80
    ? '#14866d'
    : data.overall_score >= 60
      ? '#c98016'
      : '#c43d4a';

  document.getElementById('metric-grid').innerHTML = data.metrics.map((metric) => `
    <article class="metric-card">
      <div class="top">
        <span class="status ${escapeHtml(metric.pass_status)}">${escapeHtml(metric.pass_status)}</span>
        <span class="metric-score">${Math.round(metric.score * 100)}</span>
      </div>
      <h3>${escapeHtml(metric.name)}</h3>
      <p>${escapeHtml(metric.summary)}</p>
    </article>
  `).join('');

  document.getElementById('details').innerHTML = data.metrics.map(renderMetric).join('');
  document.getElementById('recommendation-list').innerHTML = data.recommendations.map((rec) => `
    <article class="recommendation">
      <div><span class="priority ${escapeHtml(rec.priority)}">${escapeHtml(rec.priority)}</span></div>
      <div>
        <h3>${escapeHtml(rec.title)}</h3>
        <p><strong>Why it matters</strong><br>${escapeHtml(rec.reason)}</p>
      </div>
      <div>
        <p><strong>Action</strong><br>${escapeHtml(rec.action)}</p>
        ${rec.affected_urls && rec.affected_urls.length
          ? `<p><strong>Affected</strong><br>${rec.affected_urls.slice(0, 5).map((url) =>
              `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(url)}</a>`
            ).join('<br>')}</p>`
          : ''}
      </div>
    </article>
  `).join('');
}

function renderMetric(metric) {
  const findings = metric.findings && metric.findings.length ? metric.findings : [];
  const representative = findings.slice(0, 5);
  const renderFinding = (finding) => `
  <div class="finding">
    ${Object.entries(finding).map(([key, value]) => {
      if (key === 'affected_images' && Array.isArray(value)) {
        return `
          <strong>Affected images</strong>
          <p>Short alt text is flagged for manual review; it is not automatically incorrect.</p>
          <div class="image-findings">
            ${[...new Map(value.filter(image => image.image_url).map(image => [image.image_url, image])).values()].slice(0, 3).map((image, index) => `
              <div class="image-finding">
                <strong>Image ${index + 1}</strong>
                <small>Alt text length: ${escapeHtml(image.alt_length ?? 'Unknown')}</small>
                <a href="${escapeHtml(image.image_url)}"
                   target="_blank"
                   rel="noopener noreferrer">Open image ↗</a>
              </div>
            `).join('')}
          </div>
          ${value.length > 3
            ? `<small>Showing 3 of ${value.length} affected images.</small>`
            : ''}
        `;
      }

      return `
        <strong>${escapeHtml(key.replaceAll('_', ' '))}</strong>
        ${escapeHtml(
          Array.isArray(value) || typeof value === 'object'
            ? JSON.stringify(value, null, 2)
            : value
        )}
      `;
    }).join('')}
  </div>
`;
  const initialFindings = findings.length
    ? representative.map(renderFinding).join('')
    : '<div class="finding">No affected findings detected.</div>';
  const allFindings = findings.map(renderFinding).join('');
  const toggle = findings.length > 5
    ? `<button class="findings-toggle" type="button" aria-expanded="false" onclick="toggleFindings(this)">View all ${findings.length} findings</button>`
    : '';

  return `
    <article class="detail-card">
      <h3>${escapeHtml(metric.name)}</h3>
      <p class="summary">${escapeHtml(metric.summary)}</p>
      <div class="detail-grid">
        <div>
          <strong>Why it matters</strong><p>${escapeHtml(metric.why_it_matters)}</p>
          <strong>Measurement</strong><p>${escapeHtml(metric.measurement)}</p>
        </div>
        <div>
          <strong>Good</strong><p>${escapeHtml(metric.good_result)}</p>
          <strong>Bad</strong><p>${escapeHtml(metric.bad_result)}</p>
        </div>
      </div>
      <strong>Representative findings</strong>
      <div class="finding-list" data-all='${escapeHtml(allFindings)}'>${initialFindings}</div>
      ${toggle}
    </article>
  `;
}

function toggleFindings(button) {
  const card = button.closest('.detail-card');
  const list = card.querySelector('.finding-list');
  const expanded = button.getAttribute('aria-expanded') === 'true';
  if (expanded) {
    const count = list.querySelectorAll('.finding').length;
    list.innerHTML = list.querySelectorAll('.finding').length
      ? Array.from(list.querySelectorAll('.finding')).slice(0, 5).map((node) => node.outerHTML).join('')
      : '';
    button.setAttribute('aria-expanded', 'false');
    button.textContent = `View all findings`;
  } else {
    list.innerHTML = list.dataset.all;
    button.setAttribute('aria-expanded', 'true');
    button.textContent = 'Show fewer findings';
  }
}
