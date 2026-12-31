"""Trusted HTML export, selector and event-loop smoke after audit lock updates."""
import asyncio
import importlib.metadata
import json

import nbformat
from bs4 import BeautifulSoup
from nbconvert import HTMLExporter
from tornado.ioloop import IOLoop

cell = nbformat.v4.new_markdown_cell('# SP07 dependency smoke\n\nTrusted **content**.')
cell.id = 'sp07-dependency-smoke'
notebook = nbformat.v4.new_notebook(cells=[cell])
html, _ = HTMLExporter().from_notebook_node(notebook)
soup = BeautifulSoup(html, 'html.parser')
assert any('SP07 dependency smoke' in heading.get_text() for heading in soup.select('div h1'))
assert soup.select('strong')[0].get_text() == 'content'

async def callback():
    await asyncio.sleep(0)
    return 42

loop = IOLoop()
try:
    assert loop.run_sync(callback) == 42
finally:
    loop.close()
print(json.dumps(dict(status='passed', html_export=True, descendant_selector=True, event_loop=True,
    versions={name:importlib.metadata.version(name) for name in ['nbconvert','soupsieve','tornado','bleach']})))
