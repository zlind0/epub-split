
import os
import re
from bs4 import BeautifulSoup

html_path = '/Users/lin/Documents/Code/tmp/all_epub_contents/text/part0000.html'
with open(html_path, 'r', encoding='utf-8') as f:
    html_content = f.read()

soup = BeautifulSoup(html_content, 'html.parser')
book_titles = [a.text for a in soup.select('div.kindle-cn-toc-level a')]

epub_dir = '/Users/lin/Documents/Code/tmp/汉译世界学术名著丛书'
files = os.listdir(epub_dir)

for i, title in enumerate(book_titles):
    for filename in files:
        # A simple `in` check is not enough, as some titles are subsets of others.
        # We'll check if the filename without the extension matches the title.
        if os.path.splitext(filename)[0] == title:
            old_path = os.path.join(epub_dir, filename)
            new_filename = f"{i+1:03d}_{filename}"
            new_path = os.path.join(epub_dir, new_filename)
            print(f"mv '{old_path}' '{new_path}'")
            break
