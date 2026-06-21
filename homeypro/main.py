import httpx
import uuid
import os
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException, Path, Query, status, Depends, Form, File, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session
from typing import List

from database import engine, Base, get_db
from models import User, Service, ServiceRequest, Address, ServiceProvider
from mail import send_email
from schemas import (
    ServiceRequestCreate,
    ServiceRequestUpdate,
    ServiceRequestResponse,
    ServiceListResponse,
    UserResponse,
    ProfileUpdate,
    PasswordChange,
    AddressCreate,
    AddressResponse,
    LocationSuggestion,
    ServiceProviderCreate,
    ServiceProviderResponse,
)

# OTP store: phone -> {otp, name, expires_at}
_otp_store = {}
import time


def _generate_otp():
    return str(uuid.uuid4().int)[:6]


SERVICES_LIST = [
    "Plumbing", "Painting", "Carpenter", "Electrician",
    "Electronics repair", "A/C Technician", "2 wheeler mechanic",
    "4 wheeler Mechanic", "House cleaning", "Car wash",
    "Packers & Movers", "Driver with or without Car", "Photographer",
    "Maid", "Baby sitter", "Home Nurse", "Gardner",
    "Masonry work", "Septic tank Cleaning", "Tile and Granite works",
    "Welding works", "Puncture services"
]

SERVICE_IMAGES = {
    "Plumbing": "https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=400&h=250&fit=crop&q=80",#"/static/services/plumbing.jpg"
    "Painting": "https://images.unsplash.com/photo-1562259929-b4e1fd3aef09?w=400&h=250&fit=crop&q=80",
    "Carpenter": "https://images.unsplash.com/photo-1611486212557-88be5ff6f941?w=400&h=250&fit=crop&q=80",
    "Electrician": "https://images.unsplash.com/photo-1621905252507-b35492cc74b4?w=400&h=250&fit=crop&q=80",
    "Electronics repair": "https://images.unsplash.com/photo-1597168534649-3f15c1b60f2f?w=400&h=250&fit=crop&q=80",
    "A/C Technician": "https://images.unsplash.com/photo-1585771724684-38269d6639fd?w=400&h=250&fit=crop&q=80",
    "2 wheeler mechanic": "https://images.unsplash.com/photo-1558618666-fcd25c85f82e?w=400&h=250&fit=crop&q=80",
    "4 wheeler Mechanic": "https://images.unsplash.com/photo-1530046339160-ce3e530c7d2f?w=400&h=250&fit=crop&q=80",
    "House cleaning": "https://images.unsplash.com/photo-1527515637462-cff94eecc1ac?w=400&h=250&fit=crop&q=80",
    "Car wash": "https://images.unsplash.com/photo-1520340356584-f9917d1eea6f?w=400&h=250&fit=crop&q=80",
    "Packers & Movers": "https://images.unsplash.com/photo-1600585154526-990dced4db0d?w=400&h=250&fit=crop&q=80",
    "Driver with or without Car": "https://images.unsplash.com/photo-1449965408869-eaa3f722e40d?w=400&h=250&fit=crop&q=80",
    "Photographer": "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=400&h=250&fit=crop&q=80",
    "Maid": "https://images.unsplash.com/photo-1527515637462-cff94eecc1ac?w=400&h=250&fit=crop&q=80",
    "Baby sitter": "https://images.unsplash.com/photo-1463320726281-696a485928c7?w=400&h=250&fit=crop&q=80",
    "Home Nurse": "https://images.unsplash.com/photo-1576765608866-5b51046452be?w=400&h=250&fit=crop&q=80",
    "Gardner": "https://images.unsplash.com/photo-1416879595882-3373a0480b5b?w=400&h=250&fit=crop&q=80",
    "Masonry work": "https://images.unsplash.com/photo-1613833491697-11bb3b39c652?w=400&h=250&fit=crop&q=80",
    "Septic tank Cleaning": "https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=400&h=250&fit=crop&q=80",
    "Tile and Granite works": "https://images.unsplash.com/photo-1562259929-b4e1fd3aef09?w=400&h=250&fit=crop&q=80",
    "Welding works": "https://images.unsplash.com/photo-1558618666-fcd25c85f82e?w=400&h=250&fit=crop&q=80",
    "Puncture services": "https://images.unsplash.com/photo-1558618666-fcd25c85f82e?w=400&h=250&fit=crop&q=80",
}

app = FastAPI()

# --- Pincode / Location Data ---
PINCODE_DATA: dict[str, tuple[str, str, str]] = {
    "560001": ("Shivaji Nagar", "Bengaluru", "Bengaluru Urban"),
    "560002": ("MG Road", "Bengaluru", "Bengaluru Urban"),
    "560003": ("Frazer Town", "Bengaluru", "Bengaluru Urban"),
    "560004": ("Chickpet", "Bengaluru", "Bengaluru Urban"),
    "560005": ("Malleshwaram", "Bengaluru", "Bengaluru Urban"),
    "560006": ("K R Market", "Bengaluru", "Bengaluru Urban"),
    "560007": ("V V Puram", "Bengaluru", "Bengaluru Urban"),
    "560008": ("Basavanagudi", "Bengaluru", "Bengaluru Urban"),
    "560009": ("Shantinagar", "Bengaluru", "Bengaluru Urban"),
    "560010": ("Jayanagar", "Bengaluru", "Bengaluru Urban"),
    "560011": ("Banashankari", "Bengaluru", "Bengaluru Urban"),
    "560012": ("Kengeri", "Bengaluru", "Bengaluru Urban"),
    "560013": ("Yeshwanthpur", "Bengaluru", "Bengaluru Urban"),
    "560014": ("Rajajinagar", "Bengaluru", "Bengaluru Urban"),
    "560015": ("R T Nagar", "Bengaluru", "Bengaluru Urban"),
    "560016": ("Sadashivanagar", "Bengaluru", "Bengaluru Urban"),
    "560017": ("Vijayanagar", "Bengaluru", "Bengaluru Urban"),
    "560018": ("Koramangala", "Bengaluru", "Bengaluru Urban"),
    "560019": ("Marathahalli", "Bengaluru", "Bengaluru Urban"),
    "560020": ("Hebbal", "Bengaluru", "Bengaluru Urban"),
    "560021": ("Yelahanka", "Bengaluru", "Bengaluru Urban"),
    "560022": ("Electronic City", "Bengaluru", "Bengaluru Urban"),
    "560023": ("JP Nagar", "Bengaluru", "Bengaluru Urban"),
    "560024": ("HSR Layout", "Bengaluru", "Bengaluru Urban"),
    "560025": ("BTM Layout", "Bengaluru", "Bengaluru Urban"),
    "560026": ("Whitefield", "Bengaluru", "Bengaluru Urban"),
    "560027": ("Indiranagar", "Bengaluru", "Bengaluru Urban"),
    "560028": ("Domlur", "Bengaluru", "Bengaluru Urban"),
    "560029": ("Ulsoor", "Bengaluru", "Bengaluru Urban"),
    "560030": ("HAL", "Bengaluru", "Bengaluru Urban"),
    "560031": ("Jalahalli", "Bengaluru", "Bengaluru Urban"),
    "560032": ("Peenya", "Bengaluru", "Bengaluru Urban"),
    "560033": ("Vidyaranyapura", "Bengaluru", "Bengaluru Urban"),
    "560034": ("Nagarbhavi", "Bengaluru", "Bengaluru Urban"),
    "560035": ("Kumaraswamy Layout", "Bengaluru", "Bengaluru Urban"),
    "560036": ("Padmanabhanagar", "Bengaluru", "Bengaluru Urban"),
    "560037": ("Bannerghatta Road", "Bengaluru", "Bengaluru Urban"),
    "560038": ("Kanakapura Road", "Bengaluru", "Bengaluru Urban"),
    "560039": ("Mysore Road", "Bengaluru", "Bengaluru Urban"),
    "560040": ("Magadi Road", "Bengaluru", "Bengaluru Urban"),
    "560041": ("Tumkur Road", "Bengaluru", "Bengaluru Urban"),
    "560043": ("Banaswadi", "Bengaluru", "Bengaluru Urban"),
    "560045": ("Nagawara", "Bengaluru", "Bengaluru Urban"),
    "560046": ("Thanisandra", "Bengaluru", "Bengaluru Urban"),
    "560047": ("Horamavu", "Bengaluru", "Bengaluru Urban"),
    "560048": ("KR Puram", "Bengaluru", "Bengaluru Urban"),
    "560049": ("Hoodi", "Bengaluru", "Bengaluru Urban"),
    "560050": ("Mahadevapura", "Bengaluru", "Bengaluru Urban"),
    "560051": ("Varthur", "Bengaluru", "Bengaluru Urban"),
    "560052": ("Bellandur", "Bengaluru", "Bengaluru Urban"),
    "560053": ("Sarjapur Road", "Bengaluru", "Bengaluru Urban"),
    "560054": ("Kothanur", "Bengaluru", "Bengaluru Urban"),
    "560055": ("Kasturi Nagar", "Bengaluru", "Bengaluru Urban"),
    "560056": ("Benniganahalli", "Bengaluru", "Bengaluru Urban"),
    "560057": ("M S Ramaiah Nagar", "Bengaluru", "Bengaluru Urban"),
    "560058": ("Mathikere", "Bengaluru", "Bengaluru Urban"),
    "560059": ("Kodigehalli", "Bengaluru", "Bengaluru Urban"),
    "560060": ("Ganganagar", "Bengaluru", "Bengaluru Urban"),
    "560061": ("Subramanyapura", "Bengaluru", "Bengaluru Urban"),
    "560062": ("Uttarahalli", "Bengaluru", "Bengaluru Urban"),
    "560063": ("Kengeri Satellite Town", "Bengaluru", "Bengaluru Urban"),
    "560064": ("Nayandahalli", "Bengaluru", "Bengaluru Urban"),
    "560065": ("Gottigere", "Bengaluru", "Bengaluru Urban"),
    "560066": ("Konanakunte", "Bengaluru", "Bengaluru Urban"),
    "560067": ("Doddakallasandra", "Bengaluru", "Bengaluru Urban"),
    "560068": ("Yelachenahalli", "Bengaluru", "Bengaluru Urban"),
    "560069": ("Arekere", "Bengaluru", "Bengaluru Urban"),
    "560070": ("Mico Layout", "Bengaluru", "Bengaluru Urban"),
    "560071": ("Begur", "Bengaluru", "Bengaluru Urban"),
    "560072": ("Hongasandra", "Bengaluru", "Bengaluru Urban"),
    "560073": ("Singasandra", "Bengaluru", "Bengaluru Urban"),
    "560074": ("Arakere", "Bengaluru", "Bengaluru Urban"),
    "560075": ("Hulimavu", "Bengaluru", "Bengaluru Urban"),
    "560076": ("Gottihosahalli", "Bengaluru", "Bengaluru Urban"),
    "560077": ("Hosakerehalli", "Bengaluru", "Bengaluru Urban"),
    "560078": ("Sunkadakatte", "Bengaluru", "Bengaluru Urban"),
    "560079": ("Kambipura", "Bengaluru", "Bengaluru Urban"),
    "560080": ("Gollahalli", "Bengaluru", "Bengaluru Urban"),
    "560081": ("Anjanapura", "Bengaluru", "Bengaluru Urban"),
    "560082": ("Thalaghattapura", "Bengaluru", "Bengaluru Urban"),
    "560083": ("Hemmigepura", "Bengaluru", "Bengaluru Urban"),
    "560085": ("Kudlu", "Bengaluru", "Bengaluru Urban"),
    "560086": ("Mylasandra", "Bengaluru", "Bengaluru Urban"),
    "560087": ("Chikkabellandur", "Bengaluru", "Bengaluru Urban"),
    "560088": ("Hadosiddapura", "Bengaluru", "Bengaluru Urban"),
    "560089": ("Chandapura", "Bengaluru", "Bengaluru Urban"),
    "560090": ("Jigani", "Bengaluru", "Bengaluru Urban"),
    "560091": ("Attibele", "Bengaluru", "Bengaluru Urban"),
    "560092": ("Anekal", "Bengaluru", "Bengaluru Urban"),
    "560093": ("Sarjapura", "Bengaluru", "Bengaluru Urban"),
    "560094": ("Doddaballapur", "Bengaluru", "Bengaluru Rural"),
    "560095": ("Devanahalli", "Bengaluru", "Bengaluru Rural"),
    "560096": ("Nelamangala", "Bengaluru", "Bengaluru Rural"),
    "560097": ("Hessarghatta", "Bengaluru", "Bengaluru Rural"),
    "560098": ("Chikkajala", "Bengaluru", "Bengaluru Rural"),
    "560099": ("Bagalur", "Bengaluru", "Bengaluru Rural"),
    "560100": ("Hoskote", "Bengaluru", "Bengaluru Rural"),
    "600001": ("Parrys", "Chennai", "Chennai"),
    "600002": ("Anna Salai", "Chennai", "Chennai"),
    "600003": ("Purasawalkam", "Chennai", "Chennai"),
    "600004": ("Egmore", "Chennai", "Chennai"),
    "600005": ("Nungambakkam", "Chennai", "Chennai"),
    "600006": ("Mylapore", "Chennai", "Chennai"),
    "600007": ("T Nagar", "Chennai", "Chennai"),
    "600008": ("Adyar", "Chennai", "Chennai"),
    "600009": ("Guindy", "Chennai", "Chennai"),
    "600010": ("Kodambakkam", "Chennai", "Chennai"),
    "600011": ("Chromepet", "Chennai", "Chennai"),
    "600012": ("Tambaram", "Chennai", "Chennai"),
    "600013": ("Velachery", "Chennai", "Chennai"),
    "600014": ("Thoraipakkam", "Chennai", "Chennai"),
    "600015": ("Sholinganallur", "Chennai", "Chennai"),
    "600016": ("Porur", "Chennai", "Chennai"),
    "600017": ("Ambattur", "Chennai", "Chennai"),
    "600018": ("Avadi", "Chennai", "Chennai"),
    "600019": ("Poonamallee", "Chennai", "Chennai"),
    "600020": ("Thiruvallur", "Chennai", "Thiruvallur"),
    "600021": ("Kanchipuram", "Chennai", "Kanchipuram"),
    "400001": ("Fort", "Mumbai", "Mumbai City"),
    "400002": ("Bhuleshwar", "Mumbai", "Mumbai City"),
    "400003": ("Marine Lines", "Mumbai", "Mumbai City"),
    "400004": ("Charni Road", "Mumbai", "Mumbai City"),
    "400005": ("Grant Road", "Mumbai", "Mumbai City"),
    "400006": ("Dadar", "Mumbai", "Mumbai City"),
    "400007": ("Matunga", "Mumbai", "Mumbai City"),
    "400008": ("Parel", "Mumbai", "Mumbai City"),
    "400009": ("Worli", "Mumbai", "Mumbai City"),
    "400010": ("Lower Parel", "Mumbai", "Mumbai City"),
    "400011": ("Byculla", "Mumbai", "Mumbai City"),
    "400012": ("Andheri East", "Mumbai", "Mumbai Suburban"),
    "400013": ("Andheri West", "Mumbai", "Mumbai Suburban"),
    "400014": ("Jogeshwari", "Mumbai", "Mumbai Suburban"),
    "400015": ("Goregaon", "Mumbai", "Mumbai Suburban"),
    "400016": ("Malad", "Mumbai", "Mumbai Suburban"),
    "400017": ("Kandivali", "Mumbai", "Mumbai Suburban"),
    "400018": ("Bandra", "Mumbai", "Mumbai Suburban"),
    "400019": ("Khar", "Mumbai", "Mumbai Suburban"),
    "400020": ("Santacruz", "Mumbai", "Mumbai Suburban"),
    "400021": ("Vile Parle", "Mumbai", "Mumbai Suburban"),
    "400022": ("Powai", "Mumbai", "Mumbai Suburban"),
    "400023": ("Bhandup", "Mumbai", "Mumbai Suburban"),
    "400024": ("Mulund", "Mumbai", "Mumbai Suburban"),
    "400025": ("Thane", "Thane", "Thane"),
    "400026": ("Navi Mumbai", "Navi Mumbai", "Thane"),
    "400027": ("Panvel", "Panvel", "Raigad"),
    "400028": ("Kalyan", "Kalyan", "Thane"),
    "500001": ("Afzal Gunj", "Hyderabad", "Hyderabad"),
    "500002": ("Nampally", "Hyderabad", "Hyderabad"),
    "500003": ("Himayatnagar", "Hyderabad", "Hyderabad"),
    "500004": ("Abids", "Hyderabad", "Hyderabad"),
    "500005": ("Koti", "Hyderabad", "Hyderabad"),
    "500006": ("Secunderabad", "Hyderabad", "Hyderabad"),
    "500007": ("Banjara Hills", "Hyderabad", "Hyderabad"),
    "500008": ("Jubilee Hills", "Hyderabad", "Hyderabad"),
    "500009": ("Madhapur", "Hyderabad", "Hyderabad"),
    "500010": ("Gachibowli", "Hyderabad", "Hyderabad"),
    "500011": ("Kondapur", "Hyderabad", "Hyderabad"),
    "500012": ("Hitech City", "Hyderabad", "Hyderabad"),
    "500013": ("Kukatpally", "Hyderabad", "Hyderabad"),
    "500014": ("Miyapur", "Hyderabad", "Hyderabad"),
    "500015": ("LB Nagar", "Hyderabad", "Hyderabad"),
    "500016": ("Uppal", "Hyderabad", "Hyderabad"),
    "500017": ("Dilsukhnagar", "Hyderabad", "Hyderabad"),
    "500018": ("Malakpet", "Hyderabad", "Hyderabad"),
    "500019": ("Charminar", "Hyderabad", "Hyderabad"),
    "500020": ("Mehdipatnam", "Hyderabad", "Hyderabad"),
    "110001": ("Connaught Place", "New Delhi", "Central Delhi"),
    "110002": ("Chandni Chowk", "New Delhi", "Central Delhi"),
    "110003": ("Daryaganj", "New Delhi", "Central Delhi"),
    "110004": ("Karol Bagh", "New Delhi", "Central Delhi"),
    "110005": ("Paharganj", "New Delhi", "Central Delhi"),
    "110006": ("Kashmere Gate", "New Delhi", "Central Delhi"),
    "110007": ("Kamla Nagar", "New Delhi", "North Delhi"),
    "110008": ("Model Town", "New Delhi", "North Delhi"),
    "110009": ("Rohini", "New Delhi", "North West Delhi"),
    "110010": ("Pitampura", "New Delhi", "North West Delhi"),
    "110011": ("Dwarka", "New Delhi", "South West Delhi"),
    "110012": ("Janakpuri", "New Delhi", "South West Delhi"),
    "110013": ("Rajouri Garden", "New Delhi", "West Delhi"),
    "110014": ("Patel Nagar", "New Delhi", "West Delhi"),
    "110015": ("Saket", "New Delhi", "South Delhi"),
    "110016": ("Hauz Khas", "New Delhi", "South Delhi"),
    "110017": ("Greater Kailash", "New Delhi", "South Delhi"),
    "110018": ("Lajpat Nagar", "New Delhi", "South Delhi"),
    "110019": ("Kalkaji", "New Delhi", "South Delhi"),
    "110020": ("Nehru Place", "New Delhi", "South Delhi"),
    "110021": ("Vasant Vihar", "New Delhi", "South Delhi"),
    "110022": ("Chanakyapuri", "New Delhi", "Central Delhi"),
    "110023": ("Okhla", "New Delhi", "South Delhi"),
    "110024": ("Sarita Vihar", "New Delhi", "South Delhi"),
    "110025": ("Mayur Vihar", "New Delhi", "East Delhi"),
    "110026": ("Patparganj", "New Delhi", "East Delhi"),
    "110027": ("Noida", "Noida", "Gautam Buddh Nagar"),
    "110028": ("Gurgaon", "Gurgaon", "Gurgaon"),
    "110029": ("Faridabad", "Faridabad", "Faridabad"),
    "110030": ("Ghaziabad", "Ghaziabad", "Ghaziabad"),
    "110031": ("Greater Noida", "Greater Noida", "Gautam Buddh Nagar"),
    "700001": ("B B D Bagh", "Kolkata", "Kolkata"),
    "700002": ("Esplanade", "Kolkata", "Kolkata"),
    "700003": ("Park Street", "Kolkata", "Kolkata"),
    "700004": ("Salt Lake", "Kolkata", "North 24 Parganas"),
    "700005": ("New Town", "Kolkata", "North 24 Parganas"),
    "700006": ("Howrah", "Howrah", "Howrah"),
    "700007": ("Dum Dum", "Kolkata", "North 24 Parganas"),
    "700008": ("Behala", "Kolkata", "Kolkata"),
    "700009": ("Rajarhat", "Kolkata", "North 24 Parganas"),
    "700010": ("Garia", "Kolkata", "Kolkata"),
    "700011": ("Jadavpur", "Kolkata", "Kolkata"),
    "700012": ("Ballygunge", "Kolkata", "Kolkata"),
    "700013": ("Tollygunge", "Kolkata", "Kolkata"),
    "700014": ("Barasat", "Barasat", "North 24 Parganas"),
    "695001": ("Thampanoor", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695002": ("Palayam", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695003": ("Kowdiar", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695004": ("Peroorkada", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695005": ("Kazhakootam", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695006": ("Sreekariyam", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695007": ("Kesavadasapuram", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695008": ("Vattiyoorkavu", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695009": ("Nemom", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695010": ("Poojappura", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695011": ("Attingal", "Thiruvananthapuram", "Thiruvananthapuram"),
    "695012": ("Nedumangad", "Thiruvananthapuram", "Thiruvananthapuram"),
    "682001": ("Ernakulam North", "Kochi", "Ernakulam"),
    "682002": ("Ernakulam South", "Kochi", "Ernakulam"),
    "682003": ("Kacheripady", "Kochi", "Ernakulam"),
    "682004": ("Panampilly Nagar", "Kochi", "Ernakulam"),
    "682005": ("Kadavanthra", "Kochi", "Ernakulam"),
    "682006": ("Vyttila", "Kochi", "Ernakulam"),
    "682007": ("Kalamassery", "Kochi", "Ernakulam"),
    "682008": ("Edapally", "Kochi", "Ernakulam"),
    "682009": ("Palarivattom", "Kochi", "Ernakulam"),
    "682010": ("Kakkanad", "Kochi", "Ernakulam"),
    "682011": ("Thrikkakara", "Kochi", "Ernakulam"),
    "682012": ("Maradu", "Kochi", "Ernakulam"),
    "682013": ("Tripunithura", "Kochi", "Ernakulam"),
    "682014": ("Aluva", "Kochi", "Ernakulam"),
    "682015": ("Angamaly", "Kochi", "Ernakulam"),
    "682016": ("Perumbavoor", "Kochi", "Ernakulam"),
    "682017": ("Muvattupuzha", "Kochi", "Ernakulam"),
    "673001": ("Kozhikode Beach", "Kozhikode", "Kozhikode"),
    "673002": ("Palayam", "Kozhikode", "Kozhikode"),
    "673003": ("Mankavu", "Kozhikode", "Kozhikode"),
    "673004": ("Puthiyangadi", "Kozhikode", "Kozhikode"),
    "673005": ("Nadakkavu", "Kozhikode", "Kozhikode"),
    "673006": ("Kottooli", "Kozhikode", "Kozhikode"),
    "673007": ("Kallai", "Kozhikode", "Kozhikode"),
    "673008": ("Kunnamangalam", "Kozhikode", "Kozhikode"),
    "673009": ("Chevarambalam", "Kozhikode", "Kozhikode"),
    "673010": ("Feroke", "Kozhikode", "Kozhikode"),
    "691001": ("Kollam", "Kollam", "Kollam"),
    "691002": ("Chinnakada", "Kollam", "Kollam"),
    "691003": ("Kadavoor", "Kollam", "Kollam"),
    "691004": ("Kottiyam", "Kollam", "Kollam"),
    "691005": ("Paravur", "Kollam", "Kollam"),
    "691006": ("Kundara", "Kollam", "Kollam"),
    "691007": ("Vadakkevila", "Kollam", "Kollam"),
    "691008": ("Kavanad", "Kollam", "Kollam"),
    "691009": ("Pallimukku", "Kollam", "Kollam"),
    "691010": ("Punalur", "Kollam", "Kollam"),
    "691011": ("Anchal", "Kollam", "Kollam"),
    "691012": ("Pathanapuram", "Kollam", "Kollam"),
    "688001": ("Alappuzha", "Alappuzha", "Alappuzha"),
    "688002": ("Ward 1", "Alappuzha", "Alappuzha"),
    "688003": ("Punnapra", "Alappuzha", "Alappuzha"),
    "688004": ("Cherthala", "Alappuzha", "Alappuzha"),
    "688005": ("Ambalapuzha", "Alappuzha", "Alappuzha"),
    "688006": ("Kayamkulam", "Alappuzha", "Alappuzha"),
    "688007": ("Mavelikkara", "Alappuzha", "Alappuzha"),
    "688008": ("Chengannur", "Alappuzha", "Alappuzha"),
    "688009": ("Haripad", "Alappuzha", "Alappuzha"),
    "688010": ("Thiruvalla", "Alappuzha", "Alappuzha"),
    "678001": ("Palakkad", "Palakkad", "Palakkad"),
    "678002": ("Kunnathurmedu", "Palakkad", "Palakkad"),
    "678003": ("Kallekulangara", "Palakkad", "Palakkad"),
    "678004": ("Mankara", "Palakkad", "Palakkad"),
    "678005": ("Mannarkkad", "Palakkad", "Palakkad"),
    "678006": ("Ottapalam", "Palakkad", "Palakkad"),
    "678007": ("Shoranur", "Palakkad", "Palakkad"),
    "678008": ("Pattambi", "Palakkad", "Palakkad"),
    "678009": ("Chittur", "Palakkad", "Palakkad"),
    "678010": ("Kollengode", "Palakkad", "Palakkad"),
    "680001": ("Thrissur", "Thrissur", "Thrissur"),
    "680002": ("Poothole", "Thrissur", "Thrissur"),
    "680003": ("Ollur", "Thrissur", "Thrissur"),
    "680004": ("Kuttanellur", "Thrissur", "Thrissur"),
    "680005": ("Punkunnam", "Thrissur", "Thrissur"),
    "680006": ("Kallettumkara", "Thrissur", "Thrissur"),
    "680007": ("Irinjalakuda", "Thrissur", "Thrissur"),
    "680008": ("Chalakudy", "Thrissur", "Thrissur"),
    "680009": ("Kodungallur", "Thrissur", "Thrissur"),
    "680010": ("Guruvayur", "Thrissur", "Thrissur"),
    "670001": ("Kannur", "Kannur", "Kannur"),
    "670002": ("Kannur Town", "Kannur", "Kannur"),
    "670003": ("Pallikunnu", "Kannur", "Kannur"),
    "670004": ("Pappinisseri", "Kannur", "Kannur"),
    "670005": ("Taliparamba", "Kannur", "Kannur"),
    "670006": ("Payyanur", "Kannur", "Kannur"),
    "670007": ("Thalassery", "Kannur", "Kannur"),
    "670008": ("Kuthuparamba", "Kannur", "Kannur"),
    "670009": ("Mattannur", "Kannur", "Kannur"),
    "670010": ("Iritty", "Kannur", "Kannur"),
    "380001": ("Navrangpura", "Ahmedabad", "Ahmedabad"),
    "380002": ("CG Road", "Ahmedabad", "Ahmedabad"),
    "380003": ("SG Highway", "Ahmedabad", "Ahmedabad"),
    "380004": ("Bodakdev", "Ahmedabad", "Ahmedabad"),
    "380005": ("Vadodara", "Vadodara", "Vadodara"),
    "380006": ("Surat", "Surat", "Surat"),
    "380007": ("Rajkot", "Rajkot", "Rajkot"),
    "380008": ("Gandhinagar", "Gandhinagar", "Gandhinagar"),
    "380009": ("Bhavnagar", "Bhavnagar", "Bhavnagar"),
    "380010": ("Jamnagar", "Jamnagar", "Jamnagar"),
    "380011": ("Anand", "Anand", "Anand"),
    "380012": ("Mehsana", "Mehsana", "Mehsana"),
    "302001": ("C Scheme", "Jaipur", "Jaipur"),
    "302002": ("M I Road", "Jaipur", "Jaipur"),
    "302003": ("Vaishali Nagar", "Jaipur", "Jaipur"),
    "302004": ("Mansarovar", "Jaipur", "Jaipur"),
    "302005": ("Pratap Nagar", "Jaipur", "Jaipur"),
    "302006": ("Malviya Nagar", "Jaipur", "Jaipur"),
    "302007": ("Jodhpur", "Jodhpur", "Jodhpur"),
    "302008": ("Udaipur", "Udaipur", "Udaipur"),
    "302009": ("Kota", "Kota", "Kota"),
    "302010": ("Ajmer", "Ajmer", "Ajmer"),
    "462001": ("MP Nagar", "Bhopal", "Bhopal"),
    "462002": ("Arera Hills", "Bhopal", "Bhopal"),
    "462003": ("Indrapuri", "Bhopal", "Bhopal"),
    "462004": ("Indore", "Indore", "Indore"),
    "462005": ("Gwalior", "Gwalior", "Gwalior"),
    "462006": ("Jabalpur", "Jabalpur", "Jabalpur"),
    "462007": ("Ujjain", "Ujjain", "Ujjain"),
    "800001": ("Patna", "Patna", "Patna"),
    "800002": ("Boring Road", "Patna", "Patna"),
    "800003": ("Kankarbagh", "Patna", "Patna"),
    "800004": ("Danapur", "Patna", "Patna"),
    "800005": ("Muzaffarpur", "Muzaffarpur", "Muzaffarpur"),
    "800006": ("Gaya", "Gaya", "Gaya"),
    "800007": ("Bhagalpur", "Bhagalpur", "Bhagalpur"),
    # Pune
    "411001": ("Shivajinagar", "Pune", "Pune"),
    "411002": ("Sadashiv Peth", "Pune", "Pune"),
    "411003": ("Swargate", "Pune", "Pune"),
    "411004": ("Deccan Gymkhana", "Pune", "Pune"),
    "411005": ("Koregaon Park", "Pune", "Pune"),
    "411006": ("Bibwewadi", "Pune", "Pune"),
    "411007": ("Kothrud", "Pune", "Pune"),
    "411008": ("Warje", "Pune", "Pune"),
    "411009": ("Hadapsar", "Pune", "Pune"),
    "411010": ("Kharadi", "Pune", "Pune"),
    "411011": ("Viman Nagar", "Pune", "Pune"),
    "411012": ("Hinjewadi", "Pune", "Pune"),
    "411013": ("Baner", "Pune", "Pune"),
    "411014": ("Aundh", "Pune", "Pune"),
    "411015": ("Wakad", "Pune", "Pune"),
    "411016": ("Pimpri", "Pune", "Pune"),
    "411017": ("Chinchwad", "Pune", "Pune"),
    "411018": ("Nigdi", "Pune", "Pune"),
    # Lucknow
    "226001": ("Hazratganj", "Lucknow", "Lucknow"),
    "226002": ("Gomti Nagar", "Lucknow", "Lucknow"),
    "226003": ("Aliganj", "Lucknow", "Lucknow"),
    "226004": ("Indira Nagar", "Lucknow", "Lucknow"),
    "226005": ("Rajajipuram", "Lucknow", "Lucknow"),
    "226006": ("Mahanagar", "Lucknow", "Lucknow"),
    "226007": ("Aminabad", "Lucknow", "Lucknow"),
    "226008": ("Chowk", "Lucknow", "Lucknow"),
    "226009": ("Alambagh", "Lucknow", "Lucknow"),
    "226010": ("Vibhuti Khand", "Lucknow", "Lucknow"),
    # Surat
    "395001": ("Adajan", "Surat", "Surat"),
    "395002": ("Katargam", "Surat", "Surat"),
    "395003": ("Varachha", "Surat", "Surat"),
    "395004": ("Udhna", "Surat", "Surat"),
    "395005": ("Vesu", "Surat", "Surat"),
    "395006": ("City Light", "Surat", "Surat"),
    "395007": ("Palanpur", "Surat", "Surat"),
    "395008": ("Dumas Road", "Surat", "Surat"),
    "395009": ("Athwa", "Surat", "Surat"),
    "395010": ("Piplod", "Surat", "Surat"),
    # Indore
    "452001": ("Rajwada", "Indore", "Indore"),
    "452002": ("MG Road", "Indore", "Indore"),
    "452003": ("Vijay Nagar", "Indore", "Indore"),
    "452004": ("Scheme 78", "Indore", "Indore"),
    "452005": ("Bhawar Kuan", "Indore", "Indore"),
    "452006": ("Palasia", "Indore", "Indore"),
    "452007": ("Sapna Sangeeta", "Indore", "Indore"),
    "452008": ("BDA", "Indore", "Indore"),
    "452009": ("Aerodrome Road", "Indore", "Indore"),
    "452010": ("Rau", "Indore", "Indore"),
    # Nagpur
    "440001": ("Sitabuldi", "Nagpur", "Nagpur"),
    "440002": ("Dharampeth", "Nagpur", "Nagpur"),
    "440003": ("Mahal", "Nagpur", "Nagpur"),
    "440004": ("Gandhibagh", "Nagpur", "Nagpur"),
    "440005": ("Shankar Nagar", "Nagpur", "Nagpur"),
    "440006": ("Ramdaspeth", "Nagpur", "Nagpur"),
    "440007": ("Bajaj Nagar", "Nagpur", "Nagpur"),
    "440008": ("Civil Lines", "Nagpur", "Nagpur"),
    "440009": ("Manish Nagar", "Nagpur", "Nagpur"),
    "440010": ("Wardha Road", "Nagpur", "Nagpur"),
    # Coimbatore
    "641001": ("Town Hall", "Coimbatore", "Coimbatore"),
    "641002": ("R S Puram", "Coimbatore", "Coimbatore"),
    "641003": ("Saibaba Colony", "Coimbatore", "Coimbatore"),
    "641004": ("Peelamedu", "Coimbatore", "Coimbatore"),
    "641005": ("Gandhipuram", "Coimbatore", "Coimbatore"),
    "641006": ("Singanallur", "Coimbatore", "Coimbatore"),
    "641007": ("Podanur", "Coimbatore", "Coimbatore"),
    "641008": ("Kuniyamuthur", "Coimbatore", "Coimbatore"),
    "641009": ("Vadavalli", "Coimbatore", "Coimbatore"),
    "641010": ("Thudiyalur", "Coimbatore", "Coimbatore"),
    # Mangalore
    "575001": ("Hampankatta", "Mangalore", "Dakshina Kannada"),
    "575002": ("Kodialbail", "Mangalore", "Dakshina Kannada"),
    "575003": ("Kulshekar", "Mangalore", "Dakshina Kannada"),
    "575004": ("Bajjodi", "Mangalore", "Dakshina Kannada"),
    "575005": ("Surathkal", "Mangalore", "Dakshina Kannada"),
    "575006": ("Mangaladevi", "Mangalore", "Dakshina Kannada"),
    "575007": ("Kankanady", "Mangalore", "Dakshina Kannada"),
    "575008": ("Padil", "Mangalore", "Dakshina Kannada"),
    "575009": ("Bolar", "Mangalore", "Dakshina Kannada"),
    "575010": ("Panambur", "Mangalore", "Dakshina Kannada"),
    # Mysore
    "570001": ("Mysore Palace", "Mysore", "Mysore"),
    "570002": ("Lakshmipuram", "Mysore", "Mysore"),
    "570003": ("Saraswathipuram", "Mysore", "Mysore"),
    "570004": ("V V Mohalla", "Mysore", "Mysore"),
    "570005": ("Gokulam", "Mysore", "Mysore"),
    "570006": ("Kuvempunagar", "Mysore", "Mysore"),
    "570007": ("Yadavagiri", "Mysore", "Mysore"),
    "570008": ("JP Nagar", "Mysore", "Mysore"),
    "570009": ("Hebbal", "Mysore", "Mysore"),
    "570010": ("Bogadi", "Mysore", "Mysore"),
    "570011": ("Hunsur Road", "Mysore", "Mysore"),
    "570012": ("Nanjangud", "Mysore", "Mysore"),
    # Chandigarh
    "160001": ("Sector 1", "Chandigarh", "Chandigarh"),
    "160002": ("Sector 2", "Chandigarh", "Chandigarh"),
    "160003": ("Sector 3", "Chandigarh", "Chandigarh"),
    "160004": ("Sector 4", "Chandigarh", "Chandigarh"),
    "160005": ("Sector 5", "Chandigarh", "Chandigarh"),
    "160006": ("Sector 6", "Chandigarh", "Chandigarh"),
    "160007": ("Sector 7", "Chandigarh", "Chandigarh"),
    "160008": ("Sector 8", "Chandigarh", "Chandigarh"),
    "160009": ("Sector 9", "Chandigarh", "Chandigarh"),
    "160010": ("Sector 10", "Chandigarh", "Chandigarh"),
    "160011": ("Sector 11", "Chandigarh", "Chandigarh"),
    "160012": ("Sector 12", "Chandigarh", "Chandigarh"),
    "160013": ("Sector 15", "Chandigarh", "Chandigarh"),
    "160014": ("Sector 17", "Chandigarh", "Chandigarh"),
    "160015": ("Sector 19", "Chandigarh", "Chandigarh"),
    "160016": ("Sector 20", "Chandigarh", "Chandigarh"),
    "160017": ("Sector 21", "Chandigarh", "Chandigarh"),
    "160018": ("Sector 22", "Chandigarh", "Chandigarh"),
    "160019": ("Sector 23", "Chandigarh", "Chandigarh"),
    "160020": ("Sector 26", "Chandigarh", "Chandigarh"),
    "160021": ("Sector 28", "Chandigarh", "Chandigarh"),
    "160022": ("Sector 29", "Chandigarh", "Chandigarh"),
    "160023": ("Sector 30", "Chandigarh", "Chandigarh"),
    "160024": ("Sector 31", "Chandigarh", "Chandigarh"),
    "160025": ("Sector 32", "Chandigarh", "Chandigarh"),
    "160026": ("Sector 33", "Chandigarh", "Chandigarh"),
    "160027": ("Sector 34", "Chandigarh", "Chandigarh"),
    "160028": ("Sector 35", "Chandigarh", "Chandigarh"),
    "160029": ("Sector 36", "Chandigarh", "Chandigarh"),
    "160030": ("Sector 37", "Chandigarh", "Chandigarh"),
    "160031": ("Sector 38", "Chandigarh", "Chandigarh"),
    "160032": ("Sector 39", "Chandigarh", "Chandigarh"),
    "160033": ("Sector 40", "Chandigarh", "Chandigarh"),
    "160034": ("Sector 41", "Chandigarh", "Chandigarh"),
    "160035": ("Sector 42", "Chandigarh", "Chandigarh"),
    "160036": ("Sector 43", "Chandigarh", "Chandigarh"),
    "160037": ("Sector 44", "Chandigarh", "Chandigarh"),
    "160038": ("Sector 45", "Chandigarh", "Chandigarh"),
    "160039": ("Sector 46", "Chandigarh", "Chandigarh"),
    "160040": ("Sector 47", "Chandigarh", "Chandigarh"),
    "160041": ("Sector 48", "Chandigarh", "Chandigarh"),
    "160042": ("Sector 49", "Chandigarh", "Chandigarh"),
    "160043": ("Sector 50", "Chandigarh", "Chandigarh"),
    "160044": ("Sector 51", "Chandigarh", "Chandigarh"),
    "160045": ("Sector 52", "Chandigarh", "Chandigarh"),
    "160046": ("Sector 53", "Chandigarh", "Chandigarh"),
    "160047": ("Sector 54", "Chandigarh", "Chandigarh"),
    "160048": ("Sector 55", "Chandigarh", "Chandigarh"),
    "160049": ("Sector 56", "Chandigarh", "Chandigarh"),
    "160050": ("Sector 57", "Chandigarh", "Chandigarh"),
    "160051": ("Sector 58", "Chandigarh", "Chandigarh"),
    "160052": ("Sector 59", "Chandigarh", "Chandigarh"),
    "160053": ("Sector 61", "Chandigarh", "Chandigarh"),
    "160054": ("Sector 62", "Chandigarh", "Chandigarh"),
    "160055": ("Sector 63", "Chandigarh", "Chandigarh"),
    "160056": ("Sector 64", "Chandigarh", "Chandigarh"),
    "160057": ("Sector 65", "Chandigarh", "Chandigarh"),
    "160058": ("Sector 66", "Chandigarh", "Chandigarh"),
    "160059": ("Sector 67", "Chandigarh", "Chandigarh"),
    "160060": ("Sector 68", "Chandigarh", "Chandigarh"),
    "160061": ("Sector 69", "Chandigarh", "Chandigarh"),
    "160062": ("Sector 70", "Chandigarh", "Chandigarh"),
    "160063": ("Sector 71", "Chandigarh", "Chandigarh"),
    "160064": ("Sector 18", "Chandigarh", "Chandigarh"),
    "160065": ("Sector 24", "Chandigarh", "Chandigarh"),
    "160066": ("Sector 25", "Chandigarh", "Chandigarh"),
    "160067": ("Sector 27", "Chandigarh", "Chandigarh"),
    "160068": ("Sector 14", "Chandigarh", "Chandigarh"),
    "160069": ("Sector 16", "Chandigarh", "Chandigarh"),
    "160070": ("Industrial Area", "Chandigarh", "Chandigarh"),
    # Bhubaneswar
    "751001": ("Unit 1", "Bhubaneswar", "Khordha"),
    "751002": ("Unit 2", "Bhubaneswar", "Khordha"),
    "751003": ("Unit 3", "Bhubaneswar", "Khordha"),
    "751004": ("Sahid Nagar", "Bhubaneswar", "Khordha"),
    "751005": ("Khandagiri", "Bhubaneswar", "Khordha"),
    "751006": ("Bapuji Nagar", "Bhubaneswar", "Khordha"),
    "751007": ("IRC Village", "Bhubaneswar", "Khordha"),
    "751008": ("Nayapalli", "Bhubaneswar", "Khordha"),
    "751009": ("Patiya", "Bhubaneswar", "Khordha"),
    "751010": ("Lingaraj", "Bhubaneswar", "Khordha"),
    "751011": ("Pokhariput", "Bhubaneswar", "Khordha"),
    "751012": ("Kalinga Nagar", "Bhubaneswar", "Khordha"),
    "751013": ("Chandrasekharpur", "Bhubaneswar", "Khordha"),
    "751014": ("Raghunathpur", "Bhubaneswar", "Khordha"),
    "751015": ("Mancheswar", "Bhubaneswar", "Khordha"),
    "751016": ("Baramunda", "Bhubaneswar", "Khordha"),
    # Guwahati
    "781001": ("Bhangagarh", "Guwahati", "Kamrup"),
    "781002": ("Zoo Tiniali", "Guwahati", "Kamrup"),
    "781003": ("Uzanbazar", "Guwahati", "Kamrup"),
    "781004": ("Panbazar", "Guwahati", "Kamrup"),
    "781005": ("Fancy Bazar", "Guwahati", "Kamrup"),
    "781006": ("Dispur", "Guwahati", "Kamrup"),
    "781007": ("Christian Basti", "Guwahati", "Kamrup"),
    "781008": ("Lal Ganesh", "Guwahati", "Kamrup"),
    "781009": ("Hengrabari", "Guwahati", "Kamrup"),
    "781010": ("Maligaon", "Guwahati", "Kamrup"),
    "781011": ("Beltola", "Guwahati", "Kamrup"),
    "781012": ("Kahilipara", "Guwahati", "Kamrup"),
    "781013": ("Six Mile", "Guwahati", "Kamrup"),
    "781014": ("Azara", "Guwahati", "Kamrup"),
    "781015": ("Boragaon", "Guwahati", "Kamrup"),
    "781016": ("Noonmati", "Guwahati", "Kamrup"),
    # Ranchi
    "834001": ("Main Road", "Ranchi", "Ranchi"),
    "834002": ("Ashok Nagar", "Ranchi", "Ranchi"),
    "834003": ("Doranda", "Ranchi", "Ranchi"),
    "834004": ("Bariatu", "Ranchi", "Ranchi"),
    "834005": ("Namkum", "Ranchi", "Ranchi"),
    "834006": ("Harmu", "Ranchi", "Ranchi"),
    "834007": ("Kanke", "Ranchi", "Ranchi"),
    "834008": ("Hatia", "Ranchi", "Ranchi"),
    "834009": ("Morang", "Ranchi", "Ranchi"),
    "834010": ("Tatisilwai", "Ranchi", "Ranchi"),
    # Raipur
    "492001": ("Shastri Nagar", "Raipur", "Raipur"),
    "492002": ("Moudhapara", "Raipur", "Raipur"),
    "492003": ("Pandri", "Raipur", "Raipur"),
    "492004": ("DDU Nagar", "Raipur", "Raipur"),
    "492005": ("Samta Colony", "Raipur", "Raipur"),
    "492006": ("Avanti Vihar", "Raipur", "Raipur"),
    "492007": ("Devendra Nagar", "Raipur", "Raipur"),
    "492008": ("Telibandha", "Raipur", "Raipur"),
    "492009": ("Tatibandh", "Raipur", "Raipur"),
    "492010": ("Bhatagaon", "Raipur", "Raipur"),
    "492011": ("Sakra", "Raipur", "Raipur"),
    "492012": ("Khamtarai", "Raipur", "Raipur"),
    # Dehradun
    "248001": ("Rajpur Road", "Dehradun", "Dehradun"),
    "248002": ("Clock Tower", "Dehradun", "Dehradun"),
    "248003": ("Prem Nagar", "Dehradun", "Dehradun"),
    "248004": ("Patel Nagar", "Dehradun", "Dehradun"),
    "248005": ("Ballupur", "Dehradun", "Dehradun"),
    "248006": ("Dalanwala", "Dehradun", "Dehradun"),
    "248007": ("Karanpur", "Dehradun", "Dehradun"),
    "248008": ("Sahaspur", "Dehradun", "Dehradun"),
    "248009": ("Vikasnagar", "Dehradun", "Dehradun"),
    "248010": ("Herbertpur", "Dehradun", "Dehradun"),
    "248011": ("Mussoorie", "Dehradun", "Dehradun"),
    "248012": ("Rishikesh", "Dehradun", "Dehradun"),
    # Amritsar
    "143001": ("Hall Bazar", "Amritsar", "Amritsar"),
    "143002": ("Putlighar", "Amritsar", "Amritsar"),
    "143003": ("Ranjit Avenue", "Amritsar", "Amritsar"),
    "143004": ("Lahori Gate", "Amritsar", "Amritsar"),
    "143005": ("Chheharta", "Amritsar", "Amritsar"),
    "143006": ("Majitha Road", "Amritsar", "Amritsar"),
    "143007": ("Batala Road", "Amritsar", "Amritsar"),
    "143008": ("GT Road", "Amritsar", "Amritsar"),
    "143009": ("Lawrence Road", "Amritsar", "Amritsar"),
    "143010": ("Nicholson Road", "Amritsar", "Amritsar"),
    "143011": ("Manawala", "Amritsar", "Amritsar"),
    "143012": ("Verka", "Amritsar", "Amritsar"),
    # Jodhpur
    "342001": ("Sardarpura", "Jodhpur", "Jodhpur"),
    "342002": ("Ratanada", "Jodhpur", "Jodhpur"),
    "342003": ("Paota", "Jodhpur", "Jodhpur"),
    "342004": ("Basni", "Jodhpur", "Jodhpur"),
    "342005": ("Jalori Gate", "Jodhpur", "Jodhpur"),
    "342006": ("Sojati Gate", "Jodhpur", "Jodhpur"),
    "342007": ("Mandore", "Jodhpur", "Jodhpur"),
    "342008": ("Pali Road", "Jodhpur", "Jodhpur"),
    "342009": ("Bilara", "Jodhpur", "Jodhpur"),
    "342010": ("Luni", "Jodhpur", "Jodhpur"),
    "342011": ("Mathania", "Jodhpur", "Jodhpur"),
    # Ludhiana
    "141001": ("Model Town", "Ludhiana", "Ludhiana"),
    "141002": ("Civil Lines", "Ludhiana", "Ludhiana"),
    "141003": ("Field Gunj", "Ludhiana", "Ludhiana"),
    "141004": ("Dugri", "Ludhiana", "Ludhiana"),
    "141005": ("Giaspura", "Ludhiana", "Ludhiana"),
    "141006": ("Jamalpur", "Ludhiana", "Ludhiana"),
    "141007": ("Bhai Bala Chowk", "Ludhiana", "Ludhiana"),
    "141008": ("Miller Ganj", "Ludhiana", "Ludhiana"),
    "141009": ("Sarabha Nagar", "Ludhiana", "Ludhiana"),
    "141010": ("BRS Nagar", "Ludhiana", "Ludhiana"),
    "141011": ("Shimlapuri", "Ludhiana", "Ludhiana"),
    "141012": ("Daba Road", "Ludhiana", "Ludhiana"),
    # Vijayawada
    "520001": ("Governorpet", "Vijayawada", "Krishna"),
    "520002": ("Benz Circle", "Vijayawada", "Krishna"),
    "520003": ("Labbipet", "Vijayawada", "Krishna"),
    "520004": ("One Town", "Vijayawada", "Krishna"),
    "520005": ("Patamata", "Vijayawada", "Krishna"),
    "520006": ("Gunadala", "Vijayawada", "Krishna"),
    "520007": ("Kankipadu", "Vijayawada", "Krishna"),
    "520008": ("Auto Nagar", "Vijayawada", "Krishna"),
    "520009": ("Ramavarappadu", "Vijayawada", "Krishna"),
    "520010": ("Tadigadapa", "Vijayawada", "Krishna"),
    "520011": ("Nidamanuru", "Vijayawada", "Krishna"),
    "520012": ("Gollapudi", "Vijayawada", "Krishna"),
    # Visakhapatnam
    "530001": ("Dabagardens", "Visakhapatnam", "Visakhapatnam"),
    "530002": ("Waltair", "Visakhapatnam", "Visakhapatnam"),
    "530003": ("MVP Colony", "Visakhapatnam", "Visakhapatnam"),
    "530004": ("Seethammadhara", "Visakhapatnam", "Visakhapatnam"),
    "530005": ("Kancharapalem", "Visakhapatnam", "Visakhapatnam"),
    "530006": ("Gajuwaka", "Visakhapatnam", "Visakhapatnam"),
    "530007": ("Pendurthi", "Visakhapatnam", "Visakhapatnam"),
    "530008": ("Akkayyapalem", "Visakhapatnam", "Visakhapatnam"),
    "530009": ("Madhurawada", "Visakhapatnam", "Visakhapatnam"),
    "530010": ("Kailasapuram", "Visakhapatnam", "Visakhapatnam"),
    "530011": ("Arilova", "Visakhapatnam", "Visakhapatnam"),
    "530012": ("Kommadi", "Visakhapatnam", "Visakhapatnam"),
    "530013": ("Yendada", "Visakhapatnam", "Visakhapatnam"),
    "530014": ("Rushikonda", "Visakhapatnam", "Visakhapatnam"),
    "530015": ("Chinna Waltair", "Visakhapatnam", "Visakhapatnam"),
    # Nashik
    "422001": ("Panchavati", "Nashik", "Nashik"),
    "422002": ("Mhasrul", "Nashik", "Nashik"),
    "422003": ("Gangapur Road", "Nashik", "Nashik"),
    "422004": ("College Road", "Nashik", "Nashik"),
    "422005": ("Dwarka", "Nashik", "Nashik"),
    "422006": ("Ambad", "Nashik", "Nashik"),
    "422007": ("Indira Nagar", "Nashik", "Nashik"),
    "422008": ("Sinnar", "Nashik", "Nashik"),
    "422009": ("Igatpuri", "Nashik", "Nashik"),
    "422010": ("Trimbakeshwar", "Nashik", "Nashik"),
    # Aurangabad
    "431001": ("Kranti Chowk", "Aurangabad", "Aurangabad"),
    "431002": ("CIDCO", "Aurangabad", "Aurangabad"),
    "431003": ("Harsul", "Aurangabad", "Aurangabad"),
    "431004": ("Aurangpura", "Aurangabad", "Aurangabad"),
    "431005": ("Garkheda", "Aurangabad", "Aurangabad"),
    "431006": ("Shivajinagar", "Aurangabad", "Aurangabad"),
    "431007": ("Nirala Bazar", "Aurangabad", "Aurangabad"),
    "431008": ("Chikalthana", "Aurangabad", "Aurangabad"),
    "431009": ("Waluj", "Aurangabad", "Aurangabad"),
    "431010": ("Shendra", "Aurangabad", "Aurangabad"),
    # Jabalpur
    "482001": ("Civic Centre", "Jabalpur", "Jabalpur"),
    "482002": ("Vijay Nagar", "Jabalpur", "Jabalpur"),
    "482003": ("Adhartal", "Jabalpur", "Jabalpur"),
    "482004": ("Ranital", "Jabalpur", "Jabalpur"),
    "482005": ("Gorakhpur", "Jabalpur", "Jabalpur"),
    "482006": ("Marhatal", "Jabalpur", "Jabalpur"),
    "482007": ("Madan Mahal", "Jabalpur", "Jabalpur"),
    "482008": ("Bargi", "Jabalpur", "Jabalpur"),
    "482009": ("Patan", "Jabalpur", "Jabalpur"),
    "482010": ("Sihora", "Jabalpur", "Jabalpur"),
    # Udaipur
    "313001": ("City Station", "Udaipur", "Udaipur"),
    "313002": ("Sukhadia Circle", "Udaipur", "Udaipur"),
    "313003": ("Fatehpura", "Udaipur", "Udaipur"),
    "313004": ("Hiran Magri", "Udaipur", "Udaipur"),
    "313005": ("Sector 14", "Udaipur", "Udaipur"),
    "313006": ("Sector 11", "Udaipur", "Udaipur"),
    "313007": ("Ambamata", "Udaipur", "Udaipur"),
    "313008": ("Madhuban", "Udaipur", "Udaipur"),
    "313009": ("Bhuwana", "Udaipur", "Udaipur"),
    "313010": ("Pratap Nagar", "Udaipur", "Udaipur"),
    "313011": ("Kaya", "Udaipur", "Udaipur"),
    "313012": ("Eklingpura", "Udaipur", "Udaipur"),
}

# City → State mapping
CITY_STATE_MAP: dict[str, str] = {
    "Bengaluru": "Karnataka",
    "Chennai": "Tamil Nadu",
    "Mumbai": "Maharashtra",
    "Thane": "Maharashtra",
    "Navi Mumbai": "Maharashtra",
    "Panvel": "Maharashtra",
    "Kalyan": "Maharashtra",
    "Hyderabad": "Telangana",
    "New Delhi": "Delhi",
    "Noida": "Uttar Pradesh",
    "Gurgaon": "Haryana",
    "Faridabad": "Haryana",
    "Ghaziabad": "Uttar Pradesh",
    "Greater Noida": "Uttar Pradesh",
    "Kolkata": "West Bengal",
    "Howrah": "West Bengal",
    "Barasat": "West Bengal",
    "Thiruvananthapuram": "Kerala",
    "Kochi": "Kerala",
    "Kozhikode": "Kerala",
    "Kollam": "Kerala",
    "Alappuzha": "Kerala",
    "Palakkad": "Kerala",
    "Thrissur": "Kerala",
    "Kannur": "Kerala",
    "Ahmedabad": "Gujarat",
    "Vadodara": "Gujarat",
    "Surat": "Gujarat",
    "Rajkot": "Gujarat",
    "Gandhinagar": "Gujarat",
    "Bhavnagar": "Gujarat",
    "Jamnagar": "Gujarat",
    "Anand": "Gujarat",
    "Mehsana": "Gujarat",
    "Jaipur": "Rajasthan",
    "Jodhpur": "Rajasthan",
    "Udaipur": "Rajasthan",
    "Kota": "Rajasthan",
    "Ajmer": "Rajasthan",
    "Bhopal": "Madhya Pradesh",
    "Indore": "Madhya Pradesh",
    "Gwalior": "Madhya Pradesh",
    "Jabalpur": "Madhya Pradesh",
    "Ujjain": "Madhya Pradesh",
    "Patna": "Bihar",
    "Muzaffarpur": "Bihar",
    "Gaya": "Bihar",
    "Bhagalpur": "Bihar",
    "Pune": "Maharashtra",
    "Nagpur": "Maharashtra",
    "Nashik": "Maharashtra",
    "Aurangabad": "Maharashtra",
    "Lucknow": "Uttar Pradesh",
    "Chandigarh": "Chandigarh",
    "Bhubaneswar": "Odisha",
    "Guwahati": "Assam",
    "Ranchi": "Jharkhand",
    "Raipur": "Chhattisgarh",
    "Dehradun": "Uttarakhand",
    "Rishikesh": "Uttarakhand",
    "Mussoorie": "Uttarakhand",
    "Amritsar": "Punjab",
    "Ludhiana": "Punjab",
    "Vijayawada": "Andhra Pradesh",
    "Visakhapatnam": "Andhra Pradesh",
    "Mangalore": "Karnataka",
    "Mysore": "Karnataka",
    "Coimbatore": "Tamil Nadu",
}

# Build all-locations list for autocomplete (pincode, area, city, district, state)
ALL_LOCATIONS: list[dict] = []
for pincode, (area, city, district) in PINCODE_DATA.items():
    state = CITY_STATE_MAP.get(city, "Unknown")
    ALL_LOCATIONS.append({"pincode": pincode, "area": area, "city": city, "district": district, "state": state})

# Cache for externally-resolved pincodes
_pincode_cache: dict[str, dict] = {}

app.add_middleware(SessionMiddleware, secret_key="homeypro-secret-key-change-in-prod")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    try:
        if db.query(Service).count() == 0:
            for name in SERVICES_LIST:
                db.add(Service(name=name))
            db.commit()

        if db.query(User).count() == 0:
            db.add_all([
                User(name="Alex", phone="9999999999", email="alex@homey.com", password="password"),
                User(name="Admin", phone="8888888888", email="admin@homey.com", password="admin", is_admin=1),
            ])
            db.commit()

    finally:
        db.close()


def get_current_user(request: Request):
    return request.session.get("user_name")


def get_requests_with_category(db: Session):
    rows = (
        db.query(ServiceRequest, Service.name)
        .join(Service, ServiceRequest.service_id == Service.id)
        .all()
    )
    return [
        {
            "id": r.id,
            "category": sname,
            "title": r.title,
            "date": r.date,
            "time": r.time,
            "status": r.status,
            "attachments": r.attachments,
        }
        for r, sname in rows
    ]


# --- Page Routes ---

@app.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    requests_list = get_requests_with_category(db)
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "title": "Home",
            "current_user": get_current_user(request),
            "services": SERVICES_LIST,
            "service_images": SERVICE_IMAGES,
            "requests": requests_list,
        }
    )


@app.get("/about")
def about(request: Request):
    return templates.TemplateResponse(
        request,
        "page.html",
        {
            "title": "About",
            "current_user": get_current_user(request),
            "heading": "About homey.",
            "content": "homey connects you with verified home service professionals. From plumbing to photography, we make booking and managing services seamless.",
        }
    )


@app.get("/service-provider")
def service_provider(request: Request):
    return templates.TemplateResponse(
        request,
        "page.html",
        {
            "title": "Service Provider",
            "current_user": get_current_user(request),
            "heading": "Become a Service Provider",
            "content": "Join homey's network of trusted professionals. Reach more customers, manage bookings easily, and grow your service business.",
        }
    )


@app.get("/career")
def career(request: Request):
    return templates.TemplateResponse(
        request,
        "page.html",
        {
            "title": "Career",
            "current_user": get_current_user(request),
            "heading": "Careers at homey.",
            "content": "We're building the future of home services. Join our team and help us connect millions with trusted professionals.",
        }
    )


@app.get("/contact")
def contact(request: Request):
    return templates.TemplateResponse(
        request,
        "page.html",
        {
            "title": "Contact Us",
            "current_user": get_current_user(request),
            "heading": "Contact homey.",
            "content": "Have a question or need help? Reach out to us at support@homey.com or call us at +91-1800-123-4567. We're here to help!"
        }
    )


# --- Admin Routes ---

def admin_required(request: Request):
    if not request.session.get("is_admin"):
        raise HTTPException(status_code=302, detail="Not authorized")


@app.get("/admin")
def admin_page(request: Request, db: Session = Depends(get_db)):
    if not request.session.get("is_admin"):
        return RedirectResponse(url="/login", status_code=302)
    svc_objs = db.query(Service).order_by(Service.name).all()
    providers = db.query(ServiceProvider).order_by(ServiceProvider.created_at.desc()).all()
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "title": "Admin",
            "current_user": get_current_user(request),
            "services": [s.name for s in svc_objs],
            "services_objs": svc_objs,
            "service_images": SERVICE_IMAGES,
            "providers": providers,
        }
    )


@app.get("/api/admin/requests")
def admin_get_requests(request: Request, db: Session = Depends(get_db)):
    if not request.session.get("is_admin"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    rows = (
        db.query(ServiceRequest, Service.name, User.name)
        .join(Service, ServiceRequest.service_id == Service.id)
        .join(User, ServiceRequest.user_id == User.id)
        .order_by(ServiceRequest.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "category": sname,
            "title": r.title,
            "date": r.date,
            "time": r.time,
            "status": r.status,
            "admin_comment": r.admin_comment,
            "user_name": uname,
            "user_id": r.user_id,
        }
        for r, sname, uname in rows
    ]


@app.put("/api/admin/requests/{request_id}")
def admin_update_request(
    request_id: int,
    body: ServiceRequestUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    if not request.session.get("is_admin"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    req = db.query(ServiceRequest).filter(ServiceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    req.status = body.status
    if body.admin_comment is not None:
        req.admin_comment = body.admin_comment
    db.commit()
    return {"ok": True}


@app.post("/api/admin/services")
def admin_add_service(
    request: Request,
    db: Session = Depends(get_db),
    name: str = Form(...),
    image: UploadFile = File(None),
):
    if not request.session.get("is_admin"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    existing = db.query(Service).filter(Service.name == name.strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Service already exists")
    db.add(Service(name=name.strip()))
    db.commit()
    # Add to global list so search works
    if name.strip() not in SERVICES_LIST:
        SERVICES_LIST.append(name.strip())
    # Handle image upload
    if image and image.filename:
        os.makedirs("static/services", exist_ok=True)
        ext = Path(image.filename).suffix or ".jpg"
        fname = f"{name.strip().lower().replace(' ', '_')}{ext}"
        fpath = f"static/services/{fname}"
        with open(fpath, "wb") as f:
            f.write(image.file.read())
        SERVICE_IMAGES[name.strip()] = f"/static/services/{fname}"
    return {"ok": True}


@app.put("/api/admin/services/{service_id}")
def admin_update_service(
    service_id: int,
    request: Request,
    db: Session = Depends(get_db),
    name: str = Form(...),
    image: UploadFile = File(None),
):
    if not request.session.get("is_admin"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    svc = db.query(Service).filter(Service.id == service_id).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    old_name = svc.name
    svc.name = name.strip()
    # Update SERVICES_LIST
    if old_name in SERVICES_LIST:
        SERVICES_LIST[SERVICES_LIST.index(old_name)] = name.strip()
    # Update SERVICE_IMAGES
    if old_name in SERVICE_IMAGES:
        SERVICE_IMAGES[name.strip()] = SERVICE_IMAGES.pop(old_name)
    # Handle new image upload
    if image and image.filename:
        os.makedirs("static/services", exist_ok=True)
        ext = Path(image.filename).suffix or ".jpg"
        fname = f"{name.strip().lower().replace(' ', '_')}{ext}"
        fpath = f"static/services/{fname}"
        with open(fpath, "wb") as f:
            f.write(image.file.read())
        SERVICE_IMAGES[name.strip()] = f"/static/services/{fname}"
    db.commit()
    return {"ok": True}


@app.get("/api/admin/providers")
def admin_get_providers(request: Request, db: Session = Depends(get_db)):
    if not request.session.get("is_admin"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    providers = db.query(ServiceProvider).order_by(ServiceProvider.created_at.desc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "email": p.email,
            "phone": p.phone,
            "business_name": p.business_name,
            "services_offered": p.services_offered,
            "address": p.address,
            "kyc_doc_path": p.kyc_doc_path,
            "status": p.status,
        }
        for p in providers
    ]


@app.put("/api/admin/providers/{provider_id}")
def admin_update_provider(
    provider_id: int,
    request: Request,
    db: Session = Depends(get_db),
    new_status: str = Form(...),
):
    if not request.session.get("is_admin"):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    p = db.query(ServiceProvider).filter(ServiceProvider.id == provider_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Provider not found")
    p.status = new_status
    db.commit()
    return {"ok": True}
    p = db.query(ServiceProvider).filter(ServiceProvider.id == provider_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Provider not found")
    p.status = status
    db.commit()
    return {"ok": True}


# --- Become a Service Provider ---

@app.get("/become-provider")
def become_provider_page(request: Request):
    return templates.TemplateResponse(
        request,
        "become_provider.html",
        {
            "title": "Become a Service Provider",
            "current_user": get_current_user(request),
        }
    )


@app.post("/become-provider")
def become_provider_submit(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    business_name: str = Form(...),
    services_offered: str = Form(...),
    address: str = Form(...),
    db: Session = Depends(get_db),
):
    db.add(ServiceProvider(
        name=name.strip(),
        email=email.strip().lower(),
        phone=phone.strip(),
        business_name=business_name.strip(),
        services_offered=services_offered.strip(),
        address=address.strip(),
    ))
    db.commit()
    return templates.TemplateResponse(
        request,
        "become_provider.html",
        {
            "title": "Become a Service Provider",
            "current_user": get_current_user(request),
            "submitted": True,
        }
    )


@app.get("/user-profile")
def user_profile(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        return RedirectResponse(url="/login", status_code=302)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        request.session.clear()
        return RedirectResponse(url="/login", status_code=302)
    rows = (
        db.query(ServiceRequest, Service.name)
        .join(Service, ServiceRequest.service_id == Service.id)
        .filter(ServiceRequest.user_id == user_id)
        .all()
    )
    requests_list = [
        {"id": r.id, "category": sname, "title": r.title,
         "date": r.date, "time": r.time, "status": r.status}
        for r, sname in rows
    ]
    addresses = db.query(Address).filter(Address.user_id == user_id).all()
    statuses = ["All", "Assigned", "In Progress", "Completed", "Cancelled"]
    return templates.TemplateResponse(
        request,
        "profile.html",
        {
            "title": "User Profile",
            "current_user": get_current_user(request),
            "user_obj": user,
            "requests": requests_list,
            "statuses": statuses,
            "addresses": addresses,
        }
    )


@app.get("/user-requests")
def user_requests(request: Request, db: Session = Depends(get_db)):
    requests_list = get_requests_with_category(db)
    return templates.TemplateResponse(
        request,
        "user.html",
        {
            "title": "User Requests",
            "current_user": get_current_user(request),
            "requests": requests_list,
        }
    )


@app.get("/request/{request_id}")
def request_detail(
    request: Request,
    request_id: int = Path(..., ge=100, le=999, description="The request ID to look up"),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ServiceRequest, Service.name)
        .join(Service, ServiceRequest.service_id == Service.id)
        .filter(ServiceRequest.id == request_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail=f"Request #{request_id} not found")
    r, sname = row
    req_data = {
        "id": r.id,
        "category": sname,
        "title": r.title,
        "date": r.date,
        "time": r.time,
        "status": r.status,
        "attachments": r.attachments,
    }
    return templates.TemplateResponse(
        request,
        "request_detail.html",
        {
            "title": f"Request #{request_id}",
            "current_user": get_current_user(request),
            "req": req_data,
        }
    )


@app.get("/login")
def login_get(request: Request):
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "title": "Login",
            "current_user": None,
            "error": None,
            "otp_step": False,
            "phone": "",
        }
    )


@app.post("/login")
def login_post(
    request: Request,
    phone: str = Form(...),
    db: Session = Depends(get_db),
):
    phone = phone.strip()
    if not phone.isdigit() or len(phone) < 10:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"title": "Login", "current_user": None, "error": "Enter a valid 10-digit phone number.", "otp_step": False, "phone": phone},
        )
    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        return RedirectResponse(url=f"/register?phone={phone}", status_code=302)
    otp = _generate_otp()
    _otp_store[phone] = {"otp": otp, "name": user.name, "expires": time.time() + 300}
    request.session["otp_phone"] = phone
    request.session["otp_name"] = user.name
    request.session["otp_for"] = "login"
    print(f"[OTP] {phone}: {otp}")
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "title": "Login",
            "current_user": None,
            "error": None,
            "otp_step": True,
            "phone": phone,
            "dev_otp": otp,
        }
    )


@app.post("/auth/google")
def google_auth(
    request: Request,
    credential: str = Form(...),
    db: Session = Depends(get_db),
):
    resp = httpx.get(f"https://oauth2.googleapis.com/tokeninfo?id_token={credential}", timeout=10)
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid Google token")
    data = resp.json()
    email = data.get("email", "").lower().strip()
    name = data.get("name", email.split("@")[0])
    if not email:
        raise HTTPException(status_code=400, detail="Google account has no email")
    user = db.query(User).filter(User.email == email).first()
    if not user:
        phone = "google_" + str(uuid.uuid4().int)[:10]
        user = User(name=name, phone=phone, email=email)
        db.add(user)
        db.commit()
        db.refresh(user)
    request.session["user_name"] = user.name
    request.session["user_id"] = user.id
    request.session["is_admin"] = user.is_admin or 0
    if user.is_admin:
        return RedirectResponse(url="/admin", status_code=302)
    return RedirectResponse(url="/", status_code=302)


@app.get("/register")
def register_get(request: Request, phone: str = ""):
    return templates.TemplateResponse(
        request,
        "register.html",
        {
            "title": "Register",
            "current_user": None,
            "error": None,
            "phone": phone,
            "otp_step": False,
            "name": "",
        }
    )


@app.post("/register")
def register_post(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    otp: str = Form(""),
    db: Session = Depends(get_db),
):
    phone = phone.strip()
    name = name.strip()
    if not phone.isdigit() or len(phone) < 10:
        return templates.TemplateResponse(
            request,
            "register.html",
            {"title": "Register", "current_user": None, "error": "Enter a valid 10-digit phone number.", "otp_step": False, "phone": phone, "name": name},
        )
    existing = db.query(User).filter(User.phone == phone).first()
    if existing:
        return templates.TemplateResponse(
            request,
            "register.html",
            {"title": "Register", "current_user": None, "error": "This phone number is already registered.", "otp_step": False, "phone": phone, "name": name},
        )
    # Step 1: no OTP yet — generate and show OTP field
    if not otp:
        _otp_store[phone] = {"otp": _generate_otp(), "name": name, "expires": time.time() + 300}
        request.session["otp_phone"] = phone
        request.session["otp_name"] = name
        request.session["otp_for"] = "register"
        print(f"[OTP] {phone}: {_otp_store[phone]['otp']}")
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "title": "Register",
                "current_user": None,
                "error": None,
                "otp_step": True,
                "phone": phone,
                "name": name,
                "dev_otp": _otp_store[phone]["otp"],
            }
        )
    # Step 2: verify OTP
    stored = _otp_store.get(phone)
    if not stored or time.time() > stored["expires"]:
        return templates.TemplateResponse(
            request,
            "register.html",
            {"title": "Register", "current_user": None, "error": "OTP expired. Try again.", "otp_step": False, "phone": phone, "name": name},
        )
    if otp != stored["otp"]:
        return templates.TemplateResponse(
            request,
            "register.html",
            {"title": "Register", "current_user": None, "error": "Incorrect OTP. Try again.", "otp_step": True, "phone": phone, "name": name, "dev_otp": stored["otp"]},
        )
    _otp_store.pop(phone, None)
    new_user = User(name=stored["name"], phone=phone)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    request.session["user_name"] = new_user.name
    request.session["user_id"] = new_user.id
    request.session["is_admin"] = 0
    return RedirectResponse(url="/", status_code=302)


# --- JSON API Endpoints ---

@app.get("/verify-otp")
def verify_otp_get():
    return RedirectResponse(url="/login", status_code=302)


@app.post("/verify-otp")
def verify_otp_post(
    request: Request,
    phone: str = Form(...),
    otp: str = Form(...),
    db: Session = Depends(get_db),
):
    phone = phone.strip()
    stored = _otp_store.get(phone)
    if not stored or time.time() > stored["expires"]:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"title": "Login", "current_user": None, "error": "OTP expired. Try again.", "otp_step": False, "phone": phone},
        )
    if otp != stored["otp"]:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"title": "Login", "current_user": None, "error": "Incorrect OTP. Try again.", "otp_step": True, "phone": phone, "dev_otp": stored["otp"]},
        )
    _otp_store.pop(phone, None)
    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        return RedirectResponse(url="/register", status_code=302)
    request.session["user_name"] = user.name
    request.session["user_id"] = user.id
    request.session["is_admin"] = user.is_admin or 0
    if user.is_admin:
        return RedirectResponse(url="/admin", status_code=302)
    return RedirectResponse(url="/", status_code=302)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=302)


@app.get("/api/services", response_model=ServiceListResponse)
def api_list_services(db: Session = Depends(get_db)):
    services = db.query(Service).all()
    return ServiceListResponse(total=len(services), services=[s.name for s in services])


@app.get("/api/requests", response_model=List[ServiceRequestResponse])
def api_list_requests(db: Session = Depends(get_db)):
    rows = get_requests_with_category(db)
    return [ServiceRequestResponse(**r) for r in rows]


@app.get("/api/requests/{request_id}", response_model=ServiceRequestResponse)
def api_get_request(
    request_id: int = Path(..., ge=100, le=999),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ServiceRequest, Service.name)
        .join(Service, ServiceRequest.service_id == Service.id)
        .filter(ServiceRequest.id == request_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail=f"Request #{request_id} not found")
    r, sname = row
    return ServiceRequestResponse(
        id=r.id, category=sname, title=r.title,
        date=r.date, time=r.time, status=r.status,
        attachments=r.attachments,
    )


@app.post("/api/requests", response_model=ServiceRequestResponse, status_code=status.HTTP_201_CREATED)
def api_create_request(body: ServiceRequestCreate, request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    service = db.query(Service).filter(Service.name.ilike(body.category)).first()
    if not service:
        raise HTTPException(status_code=400, detail=f"Service '{body.category}' not found")
    # Save address if requested
    if body.save_address and body.line1:
        addr = Address(
            user_id=user_id,
            line1=body.line1,
            line2=body.line2,
            pincode=body.pincode or "",
            area=body.area or "",
            city=body.city or "",
            district=body.district or "",
            state=body.state or "",
            latitude=body.latitude,
            longitude=body.longitude,
        )
        db.add(addr)
    new_req = ServiceRequest(
        user_id=user_id,
        service_id=service.id,
        title=body.title,
        date=body.date,
        time=body.time,
        status="Assigned",
    )
    db.add(new_req)
    db.commit()
    db.refresh(new_req)
    return ServiceRequestResponse(
        id=new_req.id, category=service.name, title=new_req.title,
        date=new_req.date, time=new_req.time, status=new_req.status,
        attachments=new_req.attachments,
    )


@app.put("/api/requests/{request_id}", response_model=ServiceRequestResponse)
def api_update_request_status(
    body: ServiceRequestUpdate,
    request_id: int = Path(..., ge=100, le=999),
    db: Session = Depends(get_db),
):
    req = db.query(ServiceRequest).filter(ServiceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail=f"Request #{request_id} not found")
    req.status = body.status
    db.commit()
    db.refresh(req)
    svc = db.query(Service).filter(Service.id == req.service_id).first()
    return ServiceRequestResponse(
        id=req.id, category=svc.name, title=req.title,
        date=req.date, time=req.time, status=req.status,
        attachments=req.attachments,
    )


@app.delete("/api/requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_request(
    request_id: int = Path(..., ge=100, le=999),
    db: Session = Depends(get_db),
):
    req = db.query(ServiceRequest).filter(ServiceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail=f"Request #{request_id} not found")
    db.delete(req)
    db.commit()


@app.post("/api/requests/{request_id}/attachments", status_code=status.HTTP_200_OK)
def api_upload_attachments(
    request_id: int = Path(...),
    request: Request = None,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    req = db.query(ServiceRequest).filter(ServiceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    if req.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not your request")
    MAX_TOTAL = 10 * 1024 * 1024  # 10 MB
    total_size = 0
    for f in files:
        if f.filename:
            total_size += len(f.file.read())
            f.file.seek(0)
    if total_size > MAX_TOTAL:
        raise HTTPException(status_code=413, detail=f"Total attachment size exceeds 10 MB limit ({total_size / 1024 / 1024:.1f} MB)")
    os.makedirs("static/attachments", exist_ok=True)
    urls = []
    for f in files:
        if not f.filename:
            continue
        ext = Path(f.filename).suffix or ".bin"
        fname = f"{uuid.uuid4().hex}{ext}"
        fpath = f"static/attachments/{fname}"
        with open(fpath, "wb") as buf:
            buf.write(f.file.read())
        urls.append(f"/static/attachments/{fname}")
    existing = []
    if req.attachments:
        existing = req.attachments.split(",")
    req.attachments = ",".join(existing + urls)
    db.commit()
    return {"attachments": req.attachments.split(",")}


# --- Profile API ---

@app.get("/api/user/profile", response_model=UserResponse)
def api_get_profile(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@app.put("/api/user/profile", response_model=UserResponse)
def api_update_profile(
    body: ProfileUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.name = body.name
    db.commit()
    db.refresh(user)
    request.session["user_name"] = user.name
    return user


@app.put("/api/user/password")
def api_change_password(
    body: PasswordChange,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.password:
        raise HTTPException(status_code=400, detail="Password not set. Use OTP login or Google sign-in.")
    if user.password != body.current_password:
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password = body.new_password
    db.commit()
    if user.email:
        send_email(
            to=user.email,
            subject="homey - Password Changed",
            body=f"Hi {user.name},\n\nYour homey account password has been changed successfully.\n\nIf you did not make this change, please contact us immediately.\n\nCheers,\nhomey team",
        )
    return {"message": "Password updated successfully"}


@app.post("/api/user/profile-pic", response_model=UserResponse)
async def api_upload_profile_pic(
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    form = await request.form()
    file = form.get("profile_pic")
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else "png"
    allowed = {"png", "jpg", "jpeg", "gif", "webp"}
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid file type: .{ext}. Allowed: {', '.join(allowed)}")
    filename = f"user_{user_id}_{uuid.uuid4().hex[:8]}.{ext}"
    filepath = f"static/uploads/{filename}"
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)
    user = db.query(User).filter(User.id == user_id).first()
    user.profile_pic = f"/static/uploads/{filename}"
    db.commit()
    db.refresh(user)
    return user


@app.get("/api/user/requests")
def api_user_requests(
    request: Request,
    status_filter: str = Query("All", alias="status"),
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    rows = (
        db.query(ServiceRequest, Service.name)
        .join(Service, ServiceRequest.service_id == Service.id)
        .filter(ServiceRequest.user_id == user_id)
        .all()
    )
    result = []
    for r, sname in rows:
        if status_filter == "All" or r.status == status_filter:
            result.append(ServiceRequestResponse(
                id=r.id, category=sname, title=r.title,
                date=r.date, time=r.time, status=r.status,
                attachments=r.attachments,
            ))
    return result


# --- Address API ---

@app.get("/api/user/addresses")
def api_list_addresses(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    addresses = db.query(Address).filter(Address.user_id == user_id).all()
    return addresses


@app.post("/api/user/addresses")
def api_create_address(body: AddressCreate, request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    addr = Address(
        user_id=user_id,
        line1=body.line1,
        line2=body.line2,
        pincode=body.pincode,
        area=body.area,
        city=body.city,
        district=body.district,
        state=body.state,
        latitude=body.latitude,
        longitude=body.longitude,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return addr


@app.delete("/api/user/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def api_delete_address(
    address_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not logged in")
    addr = db.query(Address).filter(Address.id == address_id, Address.user_id == user_id).first()
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found")
    db.delete(addr)
    db.commit()


# --- Pincode / Location Lookup ---

@app.get("/api/locations")
def api_search_locations(q: str = Query("", min_length=1)):
    query = q.lower().strip()
    results = []
    for loc in ALL_LOCATIONS:
        if query in loc["pincode"] or query in loc["area"].lower() or query in loc["city"].lower() or query in loc["district"].lower():
            results.append(loc)
            if len(results) >= 20:
                break
    if not results and len(query) == 6 and query.isdigit():
        # Fallback: generate a fake location suggestion
        results.append({
            "pincode": query,
            "area": f"Area near {query}",
            "city": "City",
            "district": "District",
            "state": "State",
        })
    return results


@app.get("/api/pincode/{pincode}")
def api_lookup_pincode(pincode: str = Path(..., min_length=1, max_length=10)):
    # Check cache first
    if pincode in _pincode_cache:
        return _pincode_cache[pincode]

    # Check local dataset
    data = PINCODE_DATA.get(pincode)
    if data:
        state = CITY_STATE_MAP.get(data[1], "Unknown")
        result = {"pincode": pincode, "area": data[0], "city": data[1], "district": data[2], "state": state}
        _pincode_cache[pincode] = result
        return result

    # Fallback to external India Post API
    try:
        with httpx.Client(timeout=10) as client:
            resp = client.get(f"https://api.postalpincode.in/pincode/{pincode}")
            if resp.status_code == 200:
                body = resp.json()
                if body and body[0].get("Status") == "Success" and body[0].get("PostOffice"):
                    po = body[0]["PostOffice"][0]
                    name = po.get("Name", "").strip()
                    district = po.get("District", "").strip()
                    state = po.get("State", "").strip()
                    result = {"pincode": pincode, "area": name, "city": district, "district": district, "state": state}
                    _pincode_cache[pincode] = result
                    # Add to suggestions list (avoid dupes)
                    if not any(l["pincode"] == pincode for l in ALL_LOCATIONS):
                        ALL_LOCATIONS.append(result)
                    return result
    except Exception:
        pass

    raise HTTPException(status_code=404, detail="Pincode not found")


# --- Exception Handlers ---

def _is_api_request(request: Request) -> bool:
    return request.url.path.startswith("/api/")


@app.exception_handler(422)
async def validation_handler(request: Request, exc: HTTPException):
    if _is_api_request(request):
        return JSONResponse(status_code=422, content={"detail": exc.detail or "Validation error"})
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "title": "Validation Error",
            "current_user": get_current_user(request),
            "code": 422,
            "message": "Invalid data submitted. Please check your input.",
        },
        status_code=422,
    )


@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    if _is_api_request(request):
        return JSONResponse(status_code=404, content={"detail": exc.detail or "Not found"})
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "title": "Not Found",
            "current_user": get_current_user(request),
            "code": 404,
            "message": exc.detail or "The page you're looking for doesn't exist.",
        },
        status_code=404,
    )


@app.exception_handler(400)
async def bad_request_handler(request: Request, exc: HTTPException):
    if _is_api_request(request):
        return JSONResponse(status_code=400, content={"detail": exc.detail or "Bad request"})
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "title": "Bad Request",
            "current_user": get_current_user(request),
            "code": 400,
            "message": exc.detail or "Invalid request parameters.",
        },
        status_code=400,
    )
