import os
import shutil
import zipfile
import re
from xml.etree import ElementTree as ET

# --- Configuration ---
SOURCE_DIR = 'all_epub_contents'
OUTPUT_DIR = 'split_ebooks'
TOC_FILENAME = 'toc.ncx'
OPF_FILENAME = 'content.opf'

# --- Helper Functions ---

def clean_filename(name):
    """Remove invalid characters from a string to make it a valid filename."""
    name = re.sub(r'[:/\\?*<>|"]', '_', name) 
    return name.strip()

def find_used_images(html_files, source_dir):
    """Parses HTML files to find all referenced image files."""
    used_images = set()
    img_pattern = re.compile(r'<img[^>]+src="([^"]+)"', re.IGNORECASE)

    for html_file in html_files:
        file_path = os.path.join(source_dir, html_file)
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for src in img_pattern.findall(content):
                        # The image src is relative to the HTML file. Resolve it to be
                        # relative to the SOURCE_DIR (the root of the epub content).
                        resolved_path = os.path.normpath(os.path.join(os.path.dirname(html_file), src))
                        used_images.add(resolved_path)
            except (UnicodeDecodeError, IOError):
                print(f"Warning: Could not read or decode '{file_path}'. Skipping for image scan.")
    return used_images

def create_epub(book_title, book_html_files, all_original_items, book_navpoints_elements_for_new_ncx):
    """Creates a new EPUB file for a single book."""
    safe_title = clean_filename(book_title)
    book_temp_dir = os.path.join(OUTPUT_DIR, safe_title)
    oebps_dir = os.path.join(book_temp_dir, 'OEBPS')
    meta_inf_dir = os.path.join(book_temp_dir, 'META-INF')

    print(f"Creating EPUB for: {book_title}")

    # 1. Create directory structure
    os.makedirs(oebps_dir, exist_ok=True)
    os.makedirs(meta_inf_dir, exist_ok=True)

    # 2. Write mimetype file
    with open(os.path.join(book_temp_dir, 'mimetype'), 'w', encoding='utf-8') as f:
        f.write('application/epub+zip')

    # 3. Write META-INF/container.xml
    container_xml = '''<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>'''
    with open(os.path.join(meta_inf_dir, 'container.xml'), 'w', encoding='utf-8') as f:
        f.write(container_xml)

    # 4. Determine all files needed for this book
    all_files_for_this_book = set(book_html_files)
    
    # Find images used in the book's HTML files
    used_images = find_used_images(book_html_files, SOURCE_DIR)
    all_files_for_this_book.update(used_images)

    # Add all CSS files from the original manifest (safer and they are small)
    for href in all_original_items.values():
        if href.endswith('.css'):
            all_files_for_this_book.add(href)
            
    # Add other common files like titlepage if it exists
    if 'titlepage.xhtml' in all_original_items.values():
        all_files_for_this_book.add('titlepage.xhtml')

    # 5. Copy content files
    for file_path in all_files_for_this_book:
        src_full_path = os.path.join(SOURCE_DIR, file_path)
        if os.path.exists(src_full_path):
            dest_full_path = os.path.join(oebps_dir, file_path)
            os.makedirs(os.path.dirname(dest_full_path), exist_ok=True)
            shutil.copy(src_full_path, dest_full_path)
        else:
            print(f"Warning: Missing file '{file_path}' for book '{book_title}'.")

    # 6. Generate new OPF and NCX files
    new_opf_root, new_ncx_root = generate_metadata(book_title, book_html_files, all_original_items, all_files_for_this_book, book_navpoints_elements_for_new_ncx)

    # Write new OPF
    opf_content = ET.tostring(new_opf_root, encoding='unicode', xml_declaration=True)
    with open(os.path.join(oebps_dir, OPF_FILENAME), 'w', encoding='utf-8') as f:
        f.write(opf_content)

    # Write new NCX
    ncx_content = ET.tostring(new_ncx_root, encoding='unicode', xml_declaration=True)
    with open(os.path.join(oebps_dir, TOC_FILENAME), 'w', encoding='utf-8') as f:
        f.write(ncx_content)

    # 7. Zip into an .epub file
    epub_filename = f"{safe_title}.epub"
    epub_path = os.path.join(OUTPUT_DIR, epub_filename)
    with zipfile.ZipFile(epub_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        zf.write(os.path.join(book_temp_dir, 'META-INF', 'container.xml'), 'META-INF/container.xml')

        for root, _, files in os.walk(oebps_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, book_temp_dir)
                zf.write(file_path, arcname)
    
    # 8. Clean up book-specific temporary directory
    shutil.rmtree(book_temp_dir)

def generate_metadata(title, book_html_files_for_spine, all_original_items, all_files_for_this_book, book_navpoints_elements_for_new_ncx):
    ns_opf = 'http://www.idpf.org/2007/opf'
    ns_dc = 'http://purl.org/dc/elements/1.1/'
    ET.register_namespace('dc', ns_dc)
    ET.register_namespace('opf', ns_opf)

    opf_root = ET.Element('package', {'xmlns': ns_opf, 'version': '2.0', 'unique-identifier': 'uuid_id'})
    metadata = ET.SubElement(opf_root, 'metadata')
    ET.SubElement(metadata, '{' + ns_dc + '}title').text = title
    ET.SubElement(metadata, '{' + ns_dc + '}creator', {'{' + ns_opf + '}role': 'aut'}).text = 'Unknown'
    ET.SubElement(metadata, '{' + ns_dc + '}identifier', {'id': 'uuid_id', '{' + ns_opf + '}scheme': 'uuid'}).text = 'book-uid'

    manifest = ET.SubElement(opf_root, 'manifest')
    spine = ET.SubElement(opf_root, 'spine', {'toc': 'ncx'})

    ns_ncx = 'http://www.daisy.org/z3986/2005/ncx/'
    ET.register_namespace('', ns_ncx) # Register default NCX namespace
    ncx_root = ET.Element('ncx', {'version': '2005-1', 'xml:lang': 'zho'})
    head = ET.SubElement(ncx_root, 'head')
    ET.SubElement(head, 'meta', {'name': 'dtb:uid', 'content': 'book-uid'})
    ET.SubElement(head, 'meta', {'name': 'dtb:depth', 'content': '1'})
    ET.SubElement(head, 'meta', {'name': 'dtb:totalPageCount', 'content': '0'})
    ET.SubElement(head, 'meta', {'name': 'dtb:maxPageNumber', 'content': '0'})
    doc_title = ET.SubElement(ncx_root, 'docTitle')
    ET.SubElement(doc_title, 'text').text = title
    nav_map = ET.SubElement(ncx_root, 'navMap')
    
    ET.SubElement(manifest, 'item', {'id': 'ncx', 'href': TOC_FILENAME, 'media-type': 'application/x-dtbresource+xml'})
    
    for href in sorted(list(all_files_for_this_book)):
        item_id_list = [k for k, v in all_original_items.items() if v == href]
        item_id = item_id_list[0] if item_id_list else clean_filename(href).replace('/', '_').replace('.', '_')
        
        media_type = 'application/xhtml+xml'
        if href.endswith('.css'): media_type = 'text/css'
        elif href.endswith(('.jpg', '.jpeg')): media_type = 'image/jpeg'
        elif href.endswith('.png'): media_type = 'image/png'
        elif href.endswith('.gif'): media_type = 'image/gif'

        if item_id != 'ncx':
            ET.SubElement(manifest, 'item', {'id': item_id, 'href': href, 'media-type': media_type})
    
    for file_path in book_html_files_for_spine:
        item_id_list = [k for k, v in all_original_items.items() if v == file_path]
        if item_id_list:
            spine.append(ET.Element('itemref', {'idref': item_id_list[0]}))

    book_main_navpoint = ET.SubElement(nav_map, 'navPoint', {'id': 'book-start', 'playOrder': '1'})
    nav_label = ET.SubElement(book_main_navpoint, 'ncx:navLabel', {'xmlns:ncx': ns_ncx})
    ET.SubElement(nav_label, 'ncx:text').text = title
    ET.SubElement(book_main_navpoint, 'ncx:content', {'src': book_html_files_for_spine[0] if book_html_files_for_spine else ''}) 

    for original_sub_nav_point_element in book_navpoints_elements_for_new_ncx:
        book_main_navpoint.append(original_sub_nav_point_element)

    return opf_root, ncx_root

def get_all_content_files(start_navpoint_element, ns):
    """Recursively collects all src attributes from content tags within a navPoint and its children."""
    files = set()
    content = start_navpoint_element.find('ncx:content', ns)
    if content is not None and content.get('src'):
        files.add(content.get('src').split('#')[0])

    for child_nav_point in start_navpoint_element.findall('ncx:navPoint', ns):
        files.update(get_all_content_files(child_nav_point, ns))
    
    return list(files)

def main():
    if not os.path.exists(SOURCE_DIR):
        print(f"Error: Source directory '{SOURCE_DIR}' not found.")
        return

    shutil.rmtree(OUTPUT_DIR, ignore_errors=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    opf_path = os.path.join(SOURCE_DIR, OPF_FILENAME)
    ncx_path = os.path.join(SOURCE_DIR, TOC_FILENAME)

    ET.register_namespace('', 'http://www.daisy.org/z3986/2005/ncx/')
    ncx_tree = ET.parse(ncx_path)
    ncx_root = ncx_tree.getroot()
    
    ns = {'opf': 'http://www.idpf.org/2007/opf', 'ncx': 'http://www.daisy.org/z3986/2005/ncx/'}
    opf_tree = ET.parse(opf_path)
    opf_root = opf_tree.getroot()

    all_original_items = {item.get('id'): item.get('href') for item in opf_root.find('opf:manifest', ns).findall('opf:item', ns)}
    
    spine_element = opf_root.find('opf:spine', ns)
    spine_order = [all_original_items[item.get('idref')] for item in spine_element.findall('opf:itemref', ns) if item.get('idref') in all_original_items] if spine_element is not None else []

    books_data = []
    top_level_navpoints = ncx_root.find('ncx:navMap', ns).findall('ncx:navPoint', ns)
    book_nav_points_elements = [np for np in top_level_navpoints if np.find('ncx:navLabel', ns).find('ncx:text', ns).text.strip() != "总目录"]

    for nav_point_element in book_nav_points_elements:
        title_element = nav_point_element.find('ncx:navLabel', ns).find('ncx:text', ns)
        title = title_element.text.strip() if title_element is not None else "Untitled Book"
        
        all_html_files_for_this_book = get_all_content_files(nav_point_element, ns)
        
        books_data.append({
            'title': title, 
            'all_html_files_from_toc': all_html_files_for_this_book,
            'sub_navpoints_for_new_ncx': nav_point_element.findall('ncx:navPoint', ns)
        })

    print(f"Collected {len(books_data)} books to process based on TOC.")

    for i, book_data in enumerate(books_data):
        current_book_title = book_data['title']
        current_book_all_html_files_from_toc = book_data['all_html_files_from_toc']
        book_sub_navpoints_for_new_ncx = book_data['sub_navpoints_for_new_ncx']

        first_spine_file_of_current_book = next((html_file for html_file in current_book_all_html_files_from_toc if html_file in spine_order), None)

        if first_spine_file_of_current_book is None:
            print(f"Warning: No main content files for '{current_book_title}' found in spine order. Skipping.")
            continue

        try:
            start_index_in_spine = spine_order.index(first_spine_file_of_current_book)
        except ValueError:
            print(f"Critical Error: First spine file '{first_spine_file_of_current_book}' for '{current_book_title}' not found in spine_order. Skipping.")
            continue

        end_index_in_spine = len(spine_order)
        if (i + 1) < len(books_data):
            next_book_data = books_data[i + 1]
            first_spine_file_of_next_book = next((html_file for html_file in next_book_data['all_html_files_from_toc'] if html_file in spine_order), None)
            
            if first_spine_file_of_next_book is not None:
                try:
                    end_index_in_spine = spine_order.index(first_spine_file_of_next_book)
                except ValueError:
                    pass
        
        book_html_files_for_new_spine = spine_order[start_index_in_spine:end_index_in_spine]
        all_html_files_for_book = set(book_html_files_for_new_spine) | set(current_book_all_html_files_from_toc)
        
        create_epub(
            current_book_title,
            sorted(list(all_html_files_for_book)),
            all_original_items,
            book_sub_navpoints_for_new_ncx
        )
            
    print(f"\nProcessing complete. Check the '{OUTPUT_DIR}' directory.")
    print("Done.")

if __name__ == "__main__":
    main()