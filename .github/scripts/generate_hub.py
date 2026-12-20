import json
import re
from datetime import datetime, timezone


def main():
    # 1. Читаем каталог
    with open('catalog.json', 'r', encoding='utf-8') as f:
        catalog = json.load(f)

    # 2. Сортируем: новые сверху (по date_added desc)
    catalog.sort(key=lambda x: x.get('date_added', '1970-01-01'), reverse=True)

    # 3. Считаем статистики ТОЛЬКО из фактического набора записей.
    #    Никаких hardcoded-чисел: шаблон содержит маркеры, раннер подставляет счёт.
    counts = {
        'classifiers': sum(1 for item in catalog if item.get('category') == 'classifiers'),
        'opendata': sum(1 for item in catalog if item.get('category') == 'opendata'),
        'cbr': sum(1 for item in catalog if item.get('category') == 'cbr')
    }
    total_count = len(catalog)

    unknown_count = total_count - sum(counts.values())
    if unknown_count:
        print(f"::warning::Записей с неизвестной category: {unknown_count} — "
              f"они получат бейдж «Классификатор» и не попадут в счётчики разделов")

    # 4. Генерируем HTML карточек (ВСЕ сразу, для SEO)
    def generate_card(item):
        tags_html = "".join(f"<li>{tag}</li>" for tag in item.get('tags', []))
        searchable = f"{item['code']} {item['title']} {item['description']} {' '.join(item.get('tags', []))}".lower().replace('\n', ' ')
        cat = item.get('category', 'opendata')
        badge_class = ""
        badge_text = "Классификатор"
        if cat == 'opendata':
            badge_class = "badge--opendata"
            badge_text = "Открытые данные"
        elif cat == 'cbr':
            badge_class = "badge--cbr"
            badge_text = "Банк России"
        return f'''    <article class="card" id="{item['slug']}" data-category="{cat}" data-searchable="{searchable}" title="Перейти к справочнику {item['title']}">
      <div class="card__top">
        <span class="code" title="Нажмите, чтобы скопировать">{item['code']}</span>
        <span class="badge {badge_class}">{badge_text}</span>
      </div>
      <h3><a href="{item['url']}">{item['title']}</a></h3>
      <p class="desc">{item['description']}</p>
      <ul class="tags">{tags_html}</ul>
    </article>'''

    cards_html = '\n\n'.join(generate_card(item) for item in catalog)

    # 5. Генерируем JSON-LD ItemList (в том же порядке, что и карточки)
    json_ld_items = []
    for position, item in enumerate(catalog, start=1):
        json_ld_items.append(f'''      {{"@type":"ListItem","position":{position},"name":"{item['title']}","url":"{item['url']}"}}''')
    json_ld_list = ',\n'.join(json_ld_items)

    # 6. Читаем шаблон и заменяем маркеры
    with open('template.html', 'r', encoding='utf-8') as f:
        html_content = f.read()

    updated_date = datetime.now(timezone.utc).strftime('%d.%m.%Y')

    replacements = {
        '{{COUNT_CLASSIFIERS}}': str(counts['classifiers']),
        '{{COUNT_OPENDATA}}': str(counts['opendata']),
        '{{COUNT_CBR}}': str(counts['cbr']),
        '{{TOTAL_COUNT}}': str(total_count),
        '{{UPDATED_DATE}}': updated_date,
        '{{CARDS_ALL}}': cards_html,
        '{{JSON_LD_LIST}}': json_ld_list
    }

    for key, value in replacements.items():
        html_content = html_content.replace(key, value)

    # Самопроверка: ни одного нераскрытого маркера не должно остаться в артефакте
    stray = sorted(set(re.findall(r'\{\{[A-Z_]+\}\}', html_content)))
    if stray:
        raise SystemExit(f"❌ Нераскрытые маркеры в index.html: {stray}")

    # 7. Записываем результирующий index.html
    with open('index.html', 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"✅ Хаб успешно сгенерирован. Всего: {total_count} "
          f"(Классификаторы: {counts['classifiers']}, "
          f"Открытые данные: {counts['opendata']}, ЦБ: {counts['cbr']})")
    print(f"📅 Дата «Обновлено» в шапке: {updated_date}")


if __name__ == '__main__':
    main()
