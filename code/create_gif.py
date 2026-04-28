import os
import glob
import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont
import io

# 1. Define the folder where your PDFs are located
script_dir = os.path.dirname(os.path.abspath(__file__))
folder_path = os.path.join(script_dir, "..", "results", "heat_maps")

# Look for the PDF files
pdf_pattern = os.path.join(folder_path, "assignment_budget_*_of_26_map.pdf")
pdf_files = glob.glob(pdf_pattern)

# 2. Extract budget and sort descending
def extract_budget(filepath):
    filename = os.path.basename(filepath)
    parts = filename.split('_')
    try:
        return int(parts[2])
    except (IndexError, ValueError):
        return 0

pdf_files.sort(key=extract_budget, reverse=True)

images = []

print(f"Looking in: {os.path.abspath(folder_path)}")
print(f"Found {len(pdf_files)} PDFs. Converting to GIF and adding text...")

# Try to load a nice font, fallback to default if not found on the system
try:
    # Arial is standard on Windows, change to "sans-serif" or "Helvetica" if on Mac/Linux and it fails
    font = ImageFont.truetype("arial.ttf", 60) 
except IOError:
    print("Standard font not found, falling back to default...")
    font = ImageFont.load_default()

# 3. Convert each PDF to an image and draw the text
for pdf_path in pdf_files:
    # Calculate the number of closures (26 total facilities - current budget)
    budget = extract_budget(pdf_path)
    closures = 26 - budget
    label_text = f"Closures: {closures}"

    # Open and render the PDF
    doc = fitz.open(pdf_path)
    page = doc.load_page(0)
    pix = page.get_pixmap(dpi=150)
    
    # Convert to Pillow Image
    img_data = pix.tobytes("png")
    img = Image.open(io.BytesIO(img_data)).convert("RGBA")
    
    # Draw the text on the image
    draw = ImageDraw.Draw(img)
    
    # Get the bounding box of the text to calculate its width and height
    text_bbox = draw.textbbox((0, 0), label_text, font=font)
    text_width = text_bbox[2] - text_bbox[0]
    text_height = text_bbox[3] - text_bbox[1]
    
    # Position: Bottom Right (with 40 pixels padding from the edges)
    padding = 40
    x = img.width - text_width - padding
    y = img.height - text_height - padding
    
    # Draw a semi-transparent white rectangle behind the text for readability
    box_padding = 10
    draw.rectangle(
        [x - box_padding, y - box_padding, x + text_width + box_padding, y + text_height + box_padding],
        fill=(255, 255, 255, 200) # White with 200/255 opacity
    )
    
    # Draw the black text over the rectangle
    draw.text((x, y), label_text, font=font, fill=(0, 0, 0, 255))
    
    # Convert back to RGB (GIF doesn't support full RGBA transparency well)
    img = img.convert("RGB")
    
    images.append(img)
    doc.close()
    print(f"Processed: {os.path.basename(pdf_path)} -> Label: '{label_text}'")

# 4. Save as an animated GIF
if images:
    output_path = os.path.join(folder_path, "closures_slideshow.gif")
    images[0].save(
        output_path,
        save_all=True,
        append_images=images[1:],
        duration=1000,  # 1 second per slide
        loop=0          # Loop infinitely
    )
    print(f"\nSuccess! GIF saved to: {os.path.abspath(output_path)}")
else:
    print("\nNo PDF files found. Please check your folder path.")