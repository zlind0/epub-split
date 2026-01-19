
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
file_list = files.copy()

for i, title in enumerate(book_titles):
    # some book title in html is not the same as the file name
    # for example, in html it is "游叙弗伦·苏格拉底的申辩·克力同", 
    # but in file system it is "游叙弗伦·苏格拉底的申辩·克力同.epub"
    # so I need to remove the · in the title
    # another example is "逻辑哲学论 (汉译世界学术名著丛书)"
    normalized_title = title.replace("·", " ").replace("（", "(").replace("）", ")")
    
    found = False
    for filename in file_list:
        normalized_filename = os.path.splitext(filename)[0].replace("·", " ")
        if normalized_filename == normalized_title or normalized_filename == title:
            old_path = os.path.join(epub_dir, filename)
            new_filename = f"{i+1:03d}_{filename}"
            new_path = os.path.join(epub_dir, new_filename)
            print(f"mv '{old_path}' '{new_path}'")
            file_list.remove(filename)
            found = True
            break
    if not found:
        print(f"# Did not find a match for: {title}")
