
import re
from pathlib import Path

# Define the path to the documentation directory.
# __file__ gives the current Python file's location.
# resolve() converts it into an absolute path.
# parents[2] moves two directory levels upward.
# Then we navigate to data/docs.
DOCS_DIR = Path(__file__).resolve().parents[2] / "data" / "docs"

# Maximum number of characters allowed in each text chunk.
MAX_CHARS = 800


def chunk_text(text, max_chars=MAX_CHARS):
    """Glue blocks (headings, paragraphs, bullets) together until max_chars."""

    # Split Markdown text wherever a blank line occurs.
    # r"\n\s*\n" matches two newlines with optional whitespace between them.
    # strip() removes leading/trailing whitespace from each block.
    # if b.strip() removes empty blocks from the resulting list.
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]

    # Initialize an empty list to store the final chunks.
    # current temporarily stores blocks being combined into one chunk.
    chunks, current = [], ""

    # Iterate through each individual block (heading, paragraph, bullet, etc.).
    for block in blocks:

        # Check two conditions:
        # 1. current already contains some text.
        # 2. Adding the new block and two newline characters would exceed max_chars.
        #
        # len(current) = existing chunk length.
        # len(block) = new block length.
        # + 2 = accounts for the two newline characters between blocks.
        if current and len(current) + len(block) + 2 > max_chars:

            # The current chunk has reached its character limit.
            # Remove unnecessary whitespace and save it in the chunks list.
            chunks.append(current.strip())

            # Reset current so that a new chunk can be started.
            current = ""

        # Append the current block followed by two newline characters.
        # This keeps a blank line between Markdown blocks.
        current += block + "\n\n"

    # After the loop, check whether any text remains in current.
    # If yes, remove extra whitespace and save the final chunk.
    if current.strip():
        chunks.append(current.strip())

    # Return the list containing all generated text chunks.
    return chunks


# Initialize an empty list to store all document chunk records.
records = []

# Recursively find all Markdown (.md) files inside DOCS_DIR.
# sorted() ensures that file paths are processed in sorted order.
for path in sorted(DOCS_DIR.rglob("*.md")):

    # Convert the absolute file path into a path relative to DOCS_DIR.
    # Example: machine_learning/knn.md
    rel = path.relative_to(DOCS_DIR)

    # Determine the document category using the first directory name.
    # Example: machine_learning/knn.md -> machine_learning
    # If the file is directly inside docs/, classify it as "misc".
    doc_type = rel.parts[0] if len(rel.parts) > 1 else "misc"

    # Read the Markdown file contents using UTF-8 encoding.
    text = path.read_text(encoding="utf-8")

    # Divide the document into chunks.
    # enumerate() provides both the chunk index and the chunk text.
    for index, chunk in enumerate(chunk_text(text)):

        # Store each chunk as a dictionary containing its metadata and text.
        records.append({

            # Create a unique ID using the relative file path and chunk index.
            # Example: machine_learning/knn.md::0
            "id": f"{rel.as_posix()}::{index}",

            # Actual text content of this chunk.
            "text": chunk,

            # Relative path of the original source document.
            "source": rel.as_posix(),

            # Category/type of the document.
            "doc_type": doc_type,

            # Position of this chunk within its original document (starts at 0).
            "chunk_index": index,
        })


# Calculate the character length of every generated chunk.
lengths = [len(r["text"]) for r in records]

# Count unique source documents.
# A document may generate multiple chunks, so we use a set to avoid duplicates.
print("documents:", len({r['source'] for r in records}))

# Display the total number of generated chunks across all documents.
print("chunks:", len(records))

# Display minimum, average and maximum chunk lengths.
# // performs integer division, removing the decimal portion.
print("min/avg/max chunk length:", min(lengths), sum(lengths) // len(lengths), max(lengths))

# Print an empty line for better output readability.
print()

# Display a heading before showing an example chunk.
print("--- example chunk ---")

# Display the text content of the first generated chunk.
print(records[0]["text"])
