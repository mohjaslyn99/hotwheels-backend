from fastapi import FastAPI, UploadFile, File
import urllib.parse
import xml.etree.ElementTree as ET
import requests
from google import genai
from PIL import Image
import io

app = FastAPI()

# 🔑 PASTE YOUR GEMINI API KEY HERE:
API_KEY = "YOUR_GEMINI_API_KEY_HERE"
client = genai.Client(api_key=API_KEY)

def get_ebay_prices(search_keyword):
    encoded_keyword = urllib.parse.quote(search_keyword)
    url = f"https://www.ebay.com/sch/i.html?_nkw={encoded_keyword}&LH_Sold=1&LH_Complete=1&_rss=1"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        response = requests.get(url, headers=headers, timeout=5)
        root = ET.fromstring(response.content)
        prices = []
        for item in root.findall('.//item'):
            description = item.find('description').text
            if "Price:" in description:
                price_part = description.split("Price:")[1].split("<")[0].strip()
                price_num = float(price_part.replace('$', '').replace(',', '').strip())
                prices.append(price_num)
        if prices:
            return {"low": min(prices), "high": max(prices), "avg": sum(prices) / len(prices), "count": len(prices)}
    except:
        pass
    return None

# This creates a web link (endpoint) for your mobile app to send photos to
@app.post("/scan")
async def scan_hotwheels(file: UploadFile = File(...)):
    # 1. Read the image bytes sent from the mobile phone
    image_bytes = await file.read()
    image = Image.open(io.BytesIO(image_bytes))
    
    # 2. AI Identification
    identify_prompt = "Analyze this toy car. Respond ONLY with: Brand, Year, Model Name, and Color."
    id_response = client.models.generate_content(model='gemini-2.5-flash', contents=[image, identify_prompt])
    identified_car = id_response.text.strip()
    
    # 3. Price Check
    price_data = get_ebay_prices(identified_car)
    if not price_data:
        # Fallback search
        fallback_prompt = f"Shorten this into just the basic Brand and Model name: {identified_car}"
        fallback_keyword = client.models.generate_content(model='gemini-2.5-flash', contents=[fallback_prompt]).text.strip()
        price_data = get_ebay_prices(fallback_keyword)
        
    price_string = f"Avg ${price_data['avg']:.2f} (${price_data['low']:.2f} - ${price_data['high']:.2f})" if price_data else "$3.00 - $7.00"

    # 4. Generate Listing
    listing_prompt = f"Write an online listing Title (max 80 chars) and Description bullets for: {identified_car}. Context: {price_string}"
    final_response = client.models.generate_content(model='gemini-2.5-flash', contents=[listing_prompt])
    
    # 5. Send data back to the mobile app as JSON
    return {
        "model": identified_car,
        "price": price_string,
        "listing": final_response.text
    }