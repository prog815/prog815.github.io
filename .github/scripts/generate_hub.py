import json
import re
import html
import os
from datetime import datetime, timezone


# Названия разделов — это только ПЕРЕВОД ключей категории в человекочитаемый вид.
# Список разделов здесь НЕ задаётся: раздел существует только тогда,
# когда он встречается в catalog.json. Поле category_label в записи
# перекрывает этот словарь.
LABELS = {
    'classifiers': 'Классификаторы',
    'opendata': 'Открытые данные',
    'cbr': 'Банк России',
    'ecb': 'Списки ЕЦБ',
}

# Подсказка порядка известных разделов в фильтре (присутствие — из данных).
KNOWN_ORDER = ['classifiers', 'opendata', 'cbr', 'ecb']

# Палитра разделов: (light, light_soft, dark, dark_soft).
# Известным ключам — фиксированный индекс, новым — следующий по кругу.
PALETTE = [
    ('#2563eb', 'rgba(37,99,235,.10)', '#60a5fa', 'rgba(96,165,250,.16)'),   # синий
    ('#7c3aed', 'rgba(124,58,237,.10)', '#a78bfa', 'rgba(167,139,250,.16)'), # фиолетовый
    ('#b45309', 'rgba(180,83,9,.12)', '#fbbf24', 'rgba(251,191,36,.16)'),    # янтарный
    ('#0f766e', 'rgba(15,118,110,.12)', '#5eead4', 'rgba(94,234,212,.16)'),  # бирюзовый
    ('#be123c', 'rgba(190,18,60,.10)', '#fb7185', 'rgba(251,113,133,.16)'),  # малиновый
    ('#15803d', 'rgba(21,128,61,.12)', '#4ade80', 'rgba(74,222,128,.16)'),   # зелёный
]
KNOWN_INDEX = {'classifiers': 0, 'opendata': 1, 'cbr': 2, 'ecb': 3}

SITEMAP_PATH = 'sitemap.xml'
HUB_URL = 'https://prog815.github.io/'


def cat_key(raw):
    """Безопасный ключ раздела из значения category: только a-z0-9-."""
    key = re.sub(r'[^a-z0-9-]+', '-', str(raw or '').lower()).strip('-')
    return key or 'other'


def plural(n, one, few, many):
    m10, m100 = n % 10, n % 100
    if m10 == 1 and m100 != 11:
        return one
    if 2 <= m10 <= 4 and (m100 < 12 or m100 > 14):
        return few
    return many


def update_sitemap(lastmod_iso):
    """
    Обновляет <lastmod> во всех записях существующего sitemap.xml.
    Состав URL НЕ меняется: новые адреса не добавляются, /data/ не появляется.
    Если sitemap.xml отсутствует — создаёт минимальный с главной страницей.
    """
    if os.path.isfile(SITEMAP_PATH):
        with open(SITEMAP_PATH, 'r', encoding='utf-8') as f:
            content = f.read()

        urls = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', content)
        data_urls = [u for u in urls if '/data/' in u]
        if data_urls:
            print(f"::warning::В sitemap.xml найдены URL из /data/ ({len(data_urls)}) — по контракту их там быть не должно: {data_urls[:5]}")

        if '<lastmod>' in content:
            new_content = re.sub(
                r'<lastmod>[^<]*</lastmod>',
                f'<lastmod>{lastmod_iso}</lastmod>',
                content,
            )
        else:
            new_content = re.sub(
                r'(<loc>[^<]*</loc>)',
                lambda m: m.group(1) + f'\n    <lastmod>{lastmod_iso}</lastmod>',
                content,
            )

        with open(SITEMAP_PATH, 'w', encoding='utf-8') as f:
            f.write(new_content)

        n = len(urls)
        print(f"🗺 sitemap.xml: lastmod → {lastmod_iso} ({n} {plural(n, 'запись', 'записи', 'записей')})")
    else:
        minimal = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            '  <url>\n'
            f'    <loc>{HUB_URL}</loc>\n'
            f'    <lastmod>{lastmod_iso}</lastmod>\n'
            '    <changefreq>daily</changefreq>\n'
            '    <priority>1.0</priority>\n'
            '  </url>\n'
            '</urlset>\n'
        )
        with open(SITEMAP_PATH, 'w', encoding='utf-8') as f:
            f.write(minimal)
        print(f"🗺 sitemap.xml создан (главная страница, lastmod {lastmod_iso})")


def main():
    # 1. Читаем каталог
    with open('catalog.json', 'r', encoding='utf-8') as f:
        catalog = json.load(f)

    # 2. Отбрасываем битые записи и сортируем: новые сверху (date_added desc)
    valid = []
    for item in catalog:
        if not isinstance(item, dict):
            print(f"::warning::Пропущена запись не-объект: {item!r}")
            continue
        missing = [k for k in ('slug', 'code', 'title', 'url') if not str(item.get(k, '')).strip()]
        if missing:
            print(f"::warning::Пропущена запись без полей {missing}: {item.get('slug', item.get('title', '?'))}")
            continue
        valid.append(item)
    catalog = valid
    catalog.sort(key=lambda x: x.get('date_added', '1970-01-01'), reverse=True)

    # 3. Собираем разделы ТОЛЬКО из фактического набора записей.
    counts = {}
    data_labels = {}
    for item in catalog:
        key = cat_key(item.get('category'))
        counts[key] = counts.get(key, 0) + 1
        if key not in data_labels:
            label = str(item.get('category_label', '') or '').strip()
            if label:
                data_labels[key] = label

    ordered_keys = [k for k in KNOWN_ORDER if k in counts]
    ordered_keys += sorted(k for k in counts if k not in ordered_keys)

    sections = []
    used_indexes = set()
    for key in ordered_keys:
        label = data_labels.get(key) or LABELS.get(key) or key.replace('-', ' ').capitalize()
        idx = KNOWN_INDEX.get(key)
        if idx is None or idx in used_indexes:
            idx = 0
            while idx in used_indexes:
                idx += 1
        used_indexes.add(idx)
        sections.append({'key': key, 'label': label, 'count': counts[key], 'palette': PALETTE[idx % len(PALETTE)]})

    total_count = len(catalog)

    if not sections:
        raise SystemExit("❌ В catalog.json нет ни одной валидной записи — витрину собирать не из чего")

    # 4. CSS разделов (цвета границ карточек и бейджей) — генерируется из набора
    cat_css = []
    for sec in sections:
        light, light_soft, dark, dark_soft = sec['palette']
        key = sec['key']
        cat_css.append(f"  :root{{--cat-{key}:{light};--cat-{key}-soft:{light_soft}}}")
        cat_css.append(f"  @media(prefers-color-scheme:dark){{:root{{--cat-{key}:{dark};--cat-{key}-soft:{dark_soft}}}}}")
        cat_css.append(f"  .card[data-category=\"{key}\"]{{border-left-color:var(--cat-{key})}}")
        cat_css.append(f"  .badge--{key}{{color:var(--cat-{key});background:var(--cat-{key}-soft);border-color:var(--cat-{key})}}")
    cat_css_block = '\n'.join(cat_css)

    # 5. Опции фильтра — генерируются из набора
    options = [f'      <option value="all">Все разделы ({total_count})</option>']
    for sec in sections:
        options.append(f'      <option value="{sec["key"]}">{html.escape(sec["label"])} ({sec["count"]})</option>')
    filter_options = '\n'.join(options)

    # 6. Фраза со счётчиками для meta/OG/Twitter — генерируется из набора
    parts = '; '.join(f"{sec['label']} — {sec['count']}" for sec in sections)
    count_phrase = (
        f"{total_count} {plural(total_count, 'справочник', 'справочника', 'справочников')} "
        f"в {len(sections)} {plural(len(sections), 'разделе', 'разделах', 'разделах')}: {parts}"
    )

    # 7. Генерируем HTML карточек (ВСЕ сразу, для SEO)
    def generate_card(item):
        key = cat_key(item.get('category'))
        tags_html = ''.join(f'<li>{html.escape(str(tag))}</li>' for tag in item.get('tags', []))
        searchable = html.escape(
            f"{item['code']} {item['title']} {item['description']} {' '.join(str(t) for t in item.get('tags', []))}".lower().replace('\n', ' '),
            quote=True
        )
        label = next((s['label'] for s in sections if s['key'] == key), key)
        return f'''    <article class="card" id="{html.escape(str(item['slug']), quote=True)}" data-category="{key}" data-searchable="{searchable}" title="Перейти к справочнику {html.escape(str(item['title']), quote=True)}">
      <div class="card__top">
        <span class="code" title="Нажмите, чтобы скопировать">{html.escape(str(item['code']))}</span>
        <span class="badge badge--{key}">{html.escape(label)}</span>
      </div>
      <h3><a href="{html.escape(str(item['url']), quote=True)}">{html.escape(str(item['title']))}</a></h3>
      <p class="desc">{html.escape(str(item['description']))}</p>
      <ul class="tags">{tags_html}</ul>
    </article>'''

    cards_html = '\n\n'.join(generate_card(item) for item in catalog)

    # 8. Генерируем JSON-LD ItemList (в том же порядке, что и карточки)
    json_ld_items = []
    for position, item in enumerate(catalog, start=1):
        name = json.dumps(str(item['title']), ensure_ascii=False)
        url = json.dumps(str(item['url']), ensure_ascii=False)
        json_ld_items.append(f'      {{"@type":"ListItem","position":{position},"name":{name},"url":{url}}}')
    json_ld_list = ',\n'.join(json_ld_items)

    # 9. Читаем шаблон и заменяем маркеры
    with open('template.html', 'r', encoding='utf-8') as f:
        html_content = f.read()

    now_utc = datetime.now(timezone.utc)
    updated_date = now_utc.strftime('%d.%m.%Y')
    sitemap_date = now_utc.strftime('%Y-%m-%d')

    replacements = {
        '{{COUNT_PHRASE}}': count_phrase,
        '{{TOTAL_COUNT}}': str(total_count),
        '{{UPDATED_DATE}}': updated_date,
        '{{FILTER_OPTIONS}}': filter_options,
        '{{CAT_CSS}}': cat_css_block,
        '{{CARDS_ALL}}': cards_html,
        '{{JSON_LD_LIST}}': json_ld_list,
    }

    for key, value in replacements.items():
        html_content = html_content.replace(key, value)

    # Самопроверка: ни одного нераскрытого маркера не должно остаться в артефакте
    stray = sorted(set(re.findall(r'\{\{[A-Z_]+\}\}', html_content)))
    if stray:
        raise SystemExit(f"❌ Нераскрытые маркеры в index.html: {stray}")

    # 10. Записываем результирующий index.html
    with open('index.html', 'w', encoding='utf-8') as f:
        f.write(html_content)

    # 11. Обновляем lastmod в sitemap.xml (состав URL не меняется)
    update_sitemap(sitemap_date)

    sections_line = ', '.join(f"{s['label']}: {s['count']}" for s in sections)
    print(f"✅ Хаб успешно сгенерирован. Всего: {total_count} ({sections_line})")
    print(f"📅 Дата «Обновлено» в шапке: {updated_date}")


if __name__ == '__main__':
    main()
