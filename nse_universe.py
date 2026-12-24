"""Alpha Sentinel — Complete NSE / BSE Equity Universe.

Curated list of ~280 actively traded Indian equities (unique symbols) covering:
  - NIFTY 50
  - NIFTY Next 50
  - NIFTY Midcap 150 (selected)
  - Popular small / micro caps
  - Key BSE-only stocks

Used as the local search index for instant autocomplete.
Stocks NOT in this list are still searchable via yfinance fallback.
"""
from __future__ import annotations
from typing import Dict, List

# Each entry: {"symbol": "<NSE_SYMBOL>", "name": "<Full Name>", "sector": "<Sector>", "cap": "Large|Mid|Small"}

NSE_UNIVERSE: List[Dict[str, str]] = [
    # =========================================================================
    # NIFTY 50  (Large Cap — India's blue-chip benchmark)
    # =========================================================================
    {"symbol": "RELIANCE", "name": "Reliance Industries Ltd", "sector": "Energy", "cap": "Large"},
    {"symbol": "TCS", "name": "Tata Consultancy Services Ltd", "sector": "Technology", "cap": "Large"},
    {"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "INFY", "name": "Infosys Ltd", "sector": "Technology", "cap": "Large"},
    {"symbol": "ICICIBANK", "name": "ICICI Bank Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "BHARTIARTL", "name": "Bharti Airtel Ltd", "sector": "Telecom", "cap": "Large"},
    {"symbol": "SBIN", "name": "State Bank of India", "sector": "Financials", "cap": "Large"},
    {"symbol": "LT", "name": "Larsen & Toubro Ltd", "sector": "Industrials", "cap": "Large"},
    {"symbol": "ITC", "name": "ITC Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "HINDUNILVR", "name": "Hindustan Unilever Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "BAJFINANCE", "name": "Bajaj Finance Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "MARUTI", "name": "Maruti Suzuki India Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "HCLTECH", "name": "HCL Technologies Ltd", "sector": "Technology", "cap": "Large"},
    {"symbol": "SUNPHARMA", "name": "Sun Pharmaceutical Industries Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "TITAN", "name": "Titan Company Ltd", "sector": "Consumer Durables", "cap": "Large"},
    {"symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "ADANIENT", "name": "Adani Enterprises Ltd", "sector": "Diversified", "cap": "Large"},
    {"symbol": "ADANIPORTS", "name": "Adani Ports & Special Economic Zone Ltd", "sector": "Logistics", "cap": "Large"},
    {"symbol": "BAJAJFINSV", "name": "Bajaj Finserv Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "NTPC", "name": "NTPC Ltd", "sector": "Power", "cap": "Large"},
    {"symbol": "POWERGRID", "name": "Power Grid Corporation of India Ltd", "sector": "Power", "cap": "Large"},
    {"symbol": "ONGC", "name": "Oil and Natural Gas Corporation Ltd", "sector": "Energy", "cap": "Large"},
    {"symbol": "TATASTEEL", "name": "Tata Steel Ltd", "sector": "Metals", "cap": "Large"},
    {"symbol": "JSWSTEEL", "name": "JSW Steel Ltd", "sector": "Metals", "cap": "Large"},
    {"symbol": "M&M", "name": "Mahindra & Mahindra Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "WIPRO", "name": "Wipro Ltd", "sector": "Technology", "cap": "Large"},
    {"symbol": "AXISBANK", "name": "Axis Bank Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "ULTRACEMCO", "name": "UltraTech Cement Ltd", "sector": "Cement", "cap": "Large"},
    {"symbol": "DRREDDY", "name": "Dr Reddys Laboratories Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "ASIANPAINT", "name": "Asian Paints Ltd", "sector": "Consumer Durables", "cap": "Large"},
    {"symbol": "NESTLEIND", "name": "Nestle India Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "COALINDIA", "name": "Coal India Ltd", "sector": "Mining", "cap": "Large"},
    {"symbol": "GRASIM", "name": "Grasim Industries Ltd", "sector": "Cement", "cap": "Large"},
    {"symbol": "DIVISLAB", "name": "Divis Laboratories Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "APOLLOHOSP", "name": "Apollo Hospitals Enterprise Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "BPCL", "name": "Bharat Petroleum Corporation Ltd", "sector": "Energy", "cap": "Large"},
    {"symbol": "CIPLA", "name": "Cipla Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "EICHERMOT", "name": "Eicher Motors Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "HEROMOTOCO", "name": "Hero MotoCorp Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "BRITANNIA", "name": "Britannia Industries Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "TECHM", "name": "Tech Mahindra Ltd", "sector": "Technology", "cap": "Large"},
    {"symbol": "INDUSINDBK", "name": "IndusInd Bank Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "TATACONSUM", "name": "Tata Consumer Products Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "SBILIFE", "name": "SBI Life Insurance Company Ltd", "sector": "Insurance", "cap": "Large"},
    {"symbol": "HDFCLIFE", "name": "HDFC Life Insurance Company Ltd", "sector": "Insurance", "cap": "Large"},
    {"symbol": "HINDALCO", "name": "Hindalco Industries Ltd", "sector": "Metals", "cap": "Large"},
    {"symbol": "TRENT", "name": "Trent Ltd", "sector": "Retail", "cap": "Large"},
    {"symbol": "SHRIRAMFIN", "name": "Shriram Finance Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "BAJAJ-AUTO", "name": "Bajaj Auto Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "BEL", "name": "Bharat Electronics Ltd", "sector": "Defence", "cap": "Large"},
    {"symbol": "TMPV", "name": "Tata Motors Passenger Vehicles Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "TMCV", "name": "Tata Motors Ltd (Commercial Vehicles)", "sector": "Automobile", "cap": "Large"},

    # =========================================================================
    # NIFTY Next 50  (Large / Upper-Mid Cap)
    # =========================================================================
    {"symbol": "ZOMATO", "name": "Eternal Ltd (Zomato)", "sector": "Consumer Services", "cap": "Large"},
    {"symbol": "ADANIGREEN", "name": "Adani Green Energy Ltd", "sector": "Power", "cap": "Large"},
    {"symbol": "ADANIPOWER", "name": "Adani Power Ltd", "sector": "Power", "cap": "Large"},
    {"symbol": "ATGL", "name": "Adani Total Gas Ltd", "sector": "Energy", "cap": "Large"},
    {"symbol": "AWL", "name": "Adani Wilmar Ltd", "sector": "FMCG", "cap": "Mid"},
    {"symbol": "AMBUJACEM", "name": "Ambuja Cements Ltd", "sector": "Cement", "cap": "Large"},
    {"symbol": "BANKBARODA", "name": "Bank of Baroda", "sector": "Financials", "cap": "Large"},
    {"symbol": "BERGEPAINT", "name": "Berger Paints India Ltd", "sector": "Consumer Durables", "cap": "Large"},
    {"symbol": "BOSCHLTD", "name": "Bosch Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "CANBK", "name": "Canara Bank", "sector": "Financials", "cap": "Large"},
    {"symbol": "CHOLAFIN", "name": "Cholamandalam Investment & Finance Co Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "COLPAL", "name": "Colgate Palmolive India Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "DABUR", "name": "Dabur India Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "DLF", "name": "DLF Ltd", "sector": "Real Estate", "cap": "Large"},
    {"symbol": "GODREJCP", "name": "Godrej Consumer Products Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "HAVELLS", "name": "Havells India Ltd", "sector": "Consumer Durables", "cap": "Large"},
    {"symbol": "HAL", "name": "Hindustan Aeronautics Ltd", "sector": "Defence", "cap": "Large"},
    {"symbol": "ICICIPRULI", "name": "ICICI Prudential Life Insurance Co Ltd", "sector": "Insurance", "cap": "Large"},
    {"symbol": "ICICIGI", "name": "ICICI Lombard General Insurance Co Ltd", "sector": "Insurance", "cap": "Large"},
    {"symbol": "INDUSTOWER", "name": "Indus Towers Ltd", "sector": "Telecom", "cap": "Large"},
    {"symbol": "IOC", "name": "Indian Oil Corporation Ltd", "sector": "Energy", "cap": "Large"},
    {"symbol": "IRCTC", "name": "Indian Railway Catering & Tourism Corp Ltd", "sector": "Consumer Services", "cap": "Mid"},
    {"symbol": "JINDALSTEL", "name": "Jindal Steel & Power Ltd", "sector": "Metals", "cap": "Large"},
    {"symbol": "JIOFIN", "name": "Jio Financial Services Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "LICI", "name": "Life Insurance Corporation of India", "sector": "Insurance", "cap": "Large"},
    {"symbol": "LTIM", "name": "LTIMindtree Ltd", "sector": "Technology", "cap": "Large"},
    {"symbol": "LUPIN", "name": "Lupin Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "MARICO", "name": "Marico Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "MAXHEALTH", "name": "Max Healthcare Institute Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "MOTHERSON", "name": "Samvardhana Motherson International Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "NAUKRI", "name": "Info Edge India Ltd", "sector": "Technology", "cap": "Large"},
    {"symbol": "PAYTM", "name": "One97 Communications Ltd (Paytm)", "sector": "Financials", "cap": "Mid"},
    {"symbol": "PFC", "name": "Power Finance Corporation Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "PIDILITIND", "name": "Pidilite Industries Ltd", "sector": "Chemicals", "cap": "Large"},
    {"symbol": "PNB", "name": "Punjab National Bank", "sector": "Financials", "cap": "Large"},
    {"symbol": "RECLTD", "name": "REC Ltd", "sector": "Financials", "cap": "Large"},
    {"symbol": "SIEMENS", "name": "Siemens Ltd", "sector": "Industrials", "cap": "Large"},
    {"symbol": "SRF", "name": "SRF Ltd", "sector": "Chemicals", "cap": "Large"},
    {"symbol": "TATAPOWER", "name": "Tata Power Company Ltd", "sector": "Power", "cap": "Large"},
    {"symbol": "TORNTPHARM", "name": "Torrent Pharmaceuticals Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "TVSMOTOR", "name": "TVS Motor Company Ltd", "sector": "Automobile", "cap": "Large"},
    {"symbol": "UNIONBANK", "name": "Union Bank of India", "sector": "Financials", "cap": "Large"},
    {"symbol": "UNITDSPR", "name": "United Spirits Ltd", "sector": "FMCG", "cap": "Large"},
    {"symbol": "VEDL", "name": "Vedanta Ltd", "sector": "Metals", "cap": "Large"},
    {"symbol": "ZYDUSLIFE", "name": "Zydus Lifesciences Ltd", "sector": "Healthcare", "cap": "Large"},

    # =========================================================================
    # Midcap — NIFTY Midcap Select / Popular Mid Caps
    # =========================================================================
    {"symbol": "ABB", "name": "ABB India Ltd", "sector": "Industrials", "cap": "Mid"},
    {"symbol": "ABCAPITAL", "name": "Aditya Birla Capital Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "ACC", "name": "ACC Ltd", "sector": "Cement", "cap": "Mid"},
    {"symbol": "ALKEM", "name": "Alkem Laboratories Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "ASHOKLEY", "name": "Ashok Leyland Ltd", "sector": "Automobile", "cap": "Mid"},
    {"symbol": "ASTRAL", "name": "Astral Ltd", "sector": "Industrials", "cap": "Mid"},
    {"symbol": "AUROPHARMA", "name": "Aurobindo Pharma Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "BALKRISIND", "name": "Balkrishna Industries Ltd", "sector": "Automobile", "cap": "Mid"},
    {"symbol": "BANDHANBNK", "name": "Bandhan Bank Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "BATAINDIA", "name": "Bata India Ltd", "sector": "Consumer Durables", "cap": "Mid"},
    {"symbol": "BHEL", "name": "Bharat Heavy Electricals Ltd", "sector": "Industrials", "cap": "Mid"},
    {"symbol": "BIOCON", "name": "Biocon Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "CANFINHOME", "name": "Can Fin Homes Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "COFORGE", "name": "Coforge Ltd", "sector": "Technology", "cap": "Mid"},
    {"symbol": "CONCOR", "name": "Container Corporation of India Ltd", "sector": "Logistics", "cap": "Mid"},
    {"symbol": "COROMANDEL", "name": "Coromandel International Ltd", "sector": "Chemicals", "cap": "Mid"},
    {"symbol": "CROMPTON", "name": "Crompton Greaves Consumer Electricals Ltd", "sector": "Consumer Durables", "cap": "Mid"},
    {"symbol": "CUMMINSIND", "name": "Cummins India Ltd", "sector": "Industrials", "cap": "Mid"},
    {"symbol": "DALBHARAT", "name": "Dalmia Bharat Ltd", "sector": "Cement", "cap": "Mid"},
    {"symbol": "DEEPAKNTR", "name": "Deepak Nitrite Ltd", "sector": "Chemicals", "cap": "Mid"},
    {"symbol": "DIXON", "name": "Dixon Technologies India Ltd", "sector": "Consumer Durables", "cap": "Mid"},
    {"symbol": "ESCORTS", "name": "Escorts Kubota Ltd", "sector": "Automobile", "cap": "Mid"},
    {"symbol": "EXIDEIND", "name": "Exide Industries Ltd", "sector": "Automobile", "cap": "Mid"},
    {"symbol": "FEDERALBNK", "name": "Federal Bank Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "GAIL", "name": "GAIL India Ltd", "sector": "Energy", "cap": "Mid"},
    {"symbol": "GLAND", "name": "Gland Pharma Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "GLENMARK", "name": "Glenmark Pharmaceuticals Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "GMRAIRPORT", "name": "GMR Airports Ltd", "sector": "Infrastructure", "cap": "Mid"},
    {"symbol": "GODREJPROP", "name": "Godrej Properties Ltd", "sector": "Real Estate", "cap": "Mid"},
    {"symbol": "HINDPETRO", "name": "Hindustan Petroleum Corporation Ltd", "sector": "Energy", "cap": "Mid"},
    {"symbol": "IDFCFIRSTB", "name": "IDFC First Bank Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "IEX", "name": "Indian Energy Exchange Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "INDHOTEL", "name": "Indian Hotels Company Ltd", "sector": "Consumer Services", "cap": "Mid"},
    {"symbol": "INDIGO", "name": "InterGlobe Aviation Ltd (IndiGo)", "sector": "Aviation", "cap": "Large"},
    {"symbol": "IPCALAB", "name": "Ipca Laboratories Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "IRFC", "name": "Indian Railway Finance Corporation Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "JUBLFOOD", "name": "Jubilant Foodworks Ltd", "sector": "Consumer Services", "cap": "Mid"},
    {"symbol": "LAURUSLABS", "name": "Laurus Labs Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "LICHSGFIN", "name": "LIC Housing Finance Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "LTTS", "name": "L&T Technology Services Ltd", "sector": "Technology", "cap": "Mid"},
    {"symbol": "MANAPPURAM", "name": "Manappuram Finance Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "MFSL", "name": "Max Financial Services Ltd", "sector": "Insurance", "cap": "Mid"},
    {"symbol": "MGL", "name": "Mahanagar Gas Ltd", "sector": "Energy", "cap": "Mid"},
    {"symbol": "MPHASIS", "name": "Mphasis Ltd", "sector": "Technology", "cap": "Mid"},
    {"symbol": "MUTHOOTFIN", "name": "Muthoot Finance Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "NAM-INDIA", "name": "Nippon Life India Asset Management Ltd", "sector": "Financials", "cap": "Mid"},
    {"symbol": "NATIONALUM", "name": "National Aluminium Company Ltd", "sector": "Metals", "cap": "Mid"},
    {"symbol": "NYKAA", "name": "FSN E-Commerce Ventures Ltd (Nykaa)", "sector": "Consumer Services", "cap": "Mid"},
    {"symbol": "OBEROIRLTY", "name": "Oberoi Realty Ltd", "sector": "Real Estate", "cap": "Mid"},
    {"symbol": "OFSS", "name": "Oracle Financial Services Software Ltd", "sector": "Technology", "cap": "Mid"},
    {"symbol": "PAGEIND", "name": "Page Industries Ltd", "sector": "Textiles", "cap": "Mid"},
    {"symbol": "PERSISTENT", "name": "Persistent Systems Ltd", "sector": "Technology", "cap": "Mid"},
    {"symbol": "PETRONET", "name": "Petronet LNG Ltd", "sector": "Energy", "cap": "Mid"},
    {"symbol": "PIIND", "name": "PI Industries Ltd", "sector": "Chemicals", "cap": "Mid"},
    {"symbol": "POLYCAB", "name": "Polycab India Ltd", "sector": "Industrials", "cap": "Mid"},
    {"symbol": "PRESTIGE", "name": "Prestige Estates Projects Ltd", "sector": "Real Estate", "cap": "Mid"},
    {"symbol": "RAMCOCEM", "name": "Ramco Cements Ltd", "sector": "Cement", "cap": "Mid"},
    {"symbol": "SAIL", "name": "Steel Authority of India Ltd", "sector": "Metals", "cap": "Mid"},
    {"symbol": "SOLARINDS", "name": "Solar Industries India Ltd", "sector": "Chemicals", "cap": "Mid"},
    {"symbol": "SUZLON", "name": "Suzlon Energy Ltd", "sector": "Energy", "cap": "Mid"},
    {"symbol": "SYNGENE", "name": "Syngene International Ltd", "sector": "Healthcare", "cap": "Mid"},
    {"symbol": "TATACHEM", "name": "Tata Chemicals Ltd", "sector": "Chemicals", "cap": "Mid"},
    {"symbol": "TATACOMM", "name": "Tata Communications Ltd", "sector": "Telecom", "cap": "Mid"},
    {"symbol": "TATAELXSI", "name": "Tata Elxsi Ltd", "sector": "Technology", "cap": "Mid"},
    {"symbol": "TORNTPOWER", "name": "Torrent Power Ltd", "sector": "Power", "cap": "Mid"},
    {"symbol": "TTML", "name": "Tata Teleservices Maharashtra Ltd", "sector": "Telecom", "cap": "Mid"},
    {"symbol": "UBL", "name": "United Breweries Ltd", "sector": "FMCG", "cap": "Mid"},
    {"symbol": "UPL", "name": "UPL Ltd", "sector": "Chemicals", "cap": "Mid"},
    {"symbol": "VOLTAS", "name": "Voltas Ltd", "sector": "Consumer Durables", "cap": "Mid"},
    {"symbol": "WHIRLPOOL", "name": "Whirlpool of India Ltd", "sector": "Consumer Durables", "cap": "Mid"},
    {"symbol": "YESBANK", "name": "Yes Bank Ltd", "sector": "Financials", "cap": "Mid"},

    # =========================================================================
    # Small / Micro Cap — Popular / High-Growth / Trending
    # =========================================================================
    {"symbol": "AAVAS", "name": "Aavas Financiers Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "AFFLE", "name": "Affle India Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "ANGEL", "name": "Angel One Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "APTUS", "name": "Aptus Value Housing Finance India Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "ATUL", "name": "Atul Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "BAJAJELEC", "name": "Bajaj Electricals Ltd", "sector": "Consumer Durables", "cap": "Small"},
    {"symbol": "BDL", "name": "Bharat Dynamics Ltd", "sector": "Defence", "cap": "Small"},
    {"symbol": "BSOFT", "name": "Birlasoft Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "CAMPUS", "name": "Campus Activewear Ltd", "sector": "Consumer Durables", "cap": "Small"},
    {"symbol": "CDSL", "name": "Central Depository Services India Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "ABREL", "name": "Aditya Birla Real Estate Ltd", "sector": "Real Estate", "cap": "Small"},
    {"symbol": "CESC", "name": "CESC Ltd", "sector": "Power", "cap": "Small"},
    {"symbol": "CGPOWER", "name": "CG Power and Industrial Solutions Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "CLEAN", "name": "Clean Science & Technology Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "COCHINSHIP", "name": "Cochin Shipyard Ltd", "sector": "Defence", "cap": "Small"},
    {"symbol": "CYIENT", "name": "Cyient Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "DELHIVERY", "name": "Delhivery Ltd", "sector": "Logistics", "cap": "Small"},
    {"symbol": "DEVYANI", "name": "Devyani International Ltd", "sector": "Consumer Services", "cap": "Small"},
    {"symbol": "DOMS", "name": "DOMS Industries Ltd", "sector": "Consumer Durables", "cap": "Small"},
    {"symbol": "EASEMYTRIP", "name": "Easy Trip Planners Ltd", "sector": "Consumer Services", "cap": "Small"},
    {"symbol": "ELECON", "name": "Elecon Engineering Company Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "EMAMILTD", "name": "Emami Ltd", "sector": "FMCG", "cap": "Small"},
    {"symbol": "FACT", "name": "Fertilisers and Chemicals Travancore Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "FINEORG", "name": "Fine Organic Industries Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "GARFIBRES", "name": "Garware Technical Fibres Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "GNFC", "name": "Gujarat Narmada Valley Fertilizers & Chemicals Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "GRINDWELL", "name": "Grindwell Norton Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "GSPL", "name": "Gujarat State Petronet Ltd", "sector": "Energy", "cap": "Small"},
    {"symbol": "HAPPSTMNDS", "name": "Happiest Minds Technologies Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "HFCL", "name": "HFCL Ltd", "sector": "Telecom", "cap": "Small"},
    {"symbol": "HOMEFIRST", "name": "Home First Finance Company India Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "HUDCO", "name": "Housing & Urban Development Corporation Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "IIFL", "name": "IIFL Finance Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "INDIANB", "name": "Indian Bank", "sector": "Financials", "cap": "Small"},
    {"symbol": "INTELLECT", "name": "Intellect Design Arena Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "IRB", "name": "IRB Infrastructure Developers Ltd", "sector": "Infrastructure", "cap": "Small"},
    {"symbol": "JKCEMENT", "name": "JK Cement Ltd", "sector": "Cement", "cap": "Small"},
    {"symbol": "JSWENERGY", "name": "JSW Energy Ltd", "sector": "Power", "cap": "Small"},
    {"symbol": "KALYANKJIL", "name": "Kalyan Jewellers India Ltd", "sector": "Consumer Durables", "cap": "Small"},
    {"symbol": "KEI", "name": "KEI Industries Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "KNR", "name": "KNR Constructions Ltd", "sector": "Infrastructure", "cap": "Small"},
    {"symbol": "KPITTECH", "name": "KPIT Technologies Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "LALPATHLAB", "name": "Dr Lal PathLabs Ltd", "sector": "Healthcare", "cap": "Small"},
    {"symbol": "LATENTVIEW", "name": "Latent View Analytics Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "LINDEINDIA", "name": "Linde India Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "LUXIND", "name": "Lux Industries Ltd", "sector": "Textiles", "cap": "Small"},
    {"symbol": "MAPMYINDIA", "name": "C.E. Info Systems Ltd (MapmyIndia)", "sector": "Technology", "cap": "Small"},
    {"symbol": "MASTEK", "name": "Mastek Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "MAZAGON", "name": "Mazagon Dock Shipbuilders Ltd", "sector": "Defence", "cap": "Small"},
    {"symbol": "MCX", "name": "Multi Commodity Exchange of India Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "MEDANTA", "name": "Global Health Ltd (Medanta)", "sector": "Healthcare", "cap": "Small"},
    {"symbol": "METROPOLIS", "name": "Metropolis Healthcare Ltd", "sector": "Healthcare", "cap": "Small"},
    {"symbol": "MMTC", "name": "MMTC Ltd", "sector": "Trading", "cap": "Small"},
    {"symbol": "MOTILALOFS", "name": "Motilal Oswal Financial Services Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "MRPL", "name": "Mangalore Refinery and Petrochemicals Ltd", "sector": "Energy", "cap": "Small"},
    {"symbol": "NATCOPHARM", "name": "Natco Pharma Ltd", "sector": "Healthcare", "cap": "Small"},
    {"symbol": "NIACL", "name": "New India Assurance Company Ltd", "sector": "Insurance", "cap": "Small"},
    {"symbol": "NHPC", "name": "NHPC Ltd", "sector": "Power", "cap": "Small"},
    {"symbol": "NLCINDIA", "name": "NLC India Ltd", "sector": "Power", "cap": "Small"},
    {"symbol": "NMDC", "name": "NMDC Ltd", "sector": "Mining", "cap": "Small"},
    {"symbol": "OLECTRA", "name": "Olectra Greentech Ltd", "sector": "Automobile", "cap": "Small"},
    {"symbol": "PGHH", "name": "Procter & Gamble Hygiene & Health Care Ltd", "sector": "FMCG", "cap": "Small"},
    {"symbol": "PHOENIXLTD", "name": "Phoenix Mills Ltd", "sector": "Real Estate", "cap": "Small"},
    {"symbol": "POLICYBZR", "name": "PB Fintech Ltd (Policybazaar)", "sector": "Financials", "cap": "Small"},
    {"symbol": "PVRINOX", "name": "PVR INOX Ltd", "sector": "Consumer Services", "cap": "Small"},
    {"symbol": "RAJESHEXPO", "name": "Rajesh Exports Ltd", "sector": "Consumer Durables", "cap": "Small"},
    {"symbol": "RALLIS", "name": "Rallis India Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "RVNL", "name": "Rail Vikas Nigam Ltd", "sector": "Infrastructure", "cap": "Small"},
    {"symbol": "SBICARD", "name": "SBI Cards and Payment Services Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "SJVN", "name": "SJVN Ltd", "sector": "Power", "cap": "Small"},
    {"symbol": "SONACOMS", "name": "Sona BLW Precision Forgings Ltd", "sector": "Automobile", "cap": "Small"},
    {"symbol": "STARHEALTH", "name": "Star Health & Allied Insurance Co Ltd", "sector": "Insurance", "cap": "Small"},
    {"symbol": "SUMICHEM", "name": "Sumitomo Chemical India Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "SUNTV", "name": "Sun TV Network Ltd", "sector": "Media", "cap": "Small"},
    {"symbol": "SUPREMEIND", "name": "Supreme Industries Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "SYRMA", "name": "Syrma SGS Technology Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "TANLA", "name": "Tanla Platforms Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "TATAINVEST", "name": "Tata Investment Corporation Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "TATATECH", "name": "Tata Technologies Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "TEAMLEASE", "name": "TeamLease Services Ltd", "sector": "Consumer Services", "cap": "Small"},
    {"symbol": "TIINDIA", "name": "Tube Investments of India Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "TRIDENT", "name": "Trident Ltd", "sector": "Textiles", "cap": "Small"},
    {"symbol": "TRIVENI", "name": "Triveni Turbine Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "VBL", "name": "Varun Beverages Ltd", "sector": "FMCG", "cap": "Small"},
    {"symbol": "ROUTE", "name": "Route Mobile Ltd", "sector": "Telecom", "cap": "Small"},
    {"symbol": "ZEEL", "name": "Zee Entertainment Enterprises Ltd", "sector": "Media", "cap": "Small"},
    {"symbol": "ZENSARTECH", "name": "Zensar Technologies Ltd", "sector": "Technology", "cap": "Small"},

    # =========================================================================
    # Trending / Recent IPO / Thematic
    # =========================================================================
    {"symbol": "MANKIND", "name": "Mankind Pharma Ltd", "sector": "Healthcare", "cap": "Large"},
    {"symbol": "CELLO", "name": "Cello World Ltd", "sector": "Consumer Durables", "cap": "Small"},
    {"symbol": "GPIL", "name": "Godawari Power and Ispat Ltd", "sector": "Metals", "cap": "Small"},
    {"symbol": "HSCL", "name": "Himadri Speciality Chemical Ltd", "sector": "Chemicals", "cap": "Small"},
    {"symbol": "IDEAFORGE", "name": "ideaForge Technology Ltd", "sector": "Defence", "cap": "Small"},
    {"symbol": "INOXWIND", "name": "Inox Wind Ltd", "sector": "Energy", "cap": "Small"},
    {"symbol": "JSL", "name": "Jindal Stainless Ltd", "sector": "Metals", "cap": "Small"},
    {"symbol": "KAYNES", "name": "Kaynes Technology India Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "LLOYDSME", "name": "Lloyds Metals and Energy Ltd", "sector": "Metals", "cap": "Small"},
    {"symbol": "NETWEB", "name": "Netweb Technologies India Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "NEWGEN", "name": "Newgen Software Technologies Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "NUCLEUS", "name": "Nucleus Software Exports Ltd", "sector": "Technology", "cap": "Small"},
    {"symbol": "PPLPHARMA", "name": "Piramal Pharma Ltd", "sector": "Healthcare", "cap": "Small"},
    {"symbol": "RBLBANK", "name": "RBL Bank Ltd", "sector": "Financials", "cap": "Small"},
    {"symbol": "SWARAJENG", "name": "Swaraj Engines Ltd", "sector": "Automobile", "cap": "Small"},
    {"symbol": "SWIGGY", "name": "Swiggy Ltd", "sector": "Consumer Services", "cap": "Mid"},
    {"symbol": "TITAGARH", "name": "Titagarh Rail Systems Ltd", "sector": "Industrials", "cap": "Small"},
    {"symbol": "WAAREE", "name": "Waaree Energies Ltd", "sector": "Energy", "cap": "Small"},
    {"symbol": "ZAGGLE", "name": "Zaggle Prepaid Ocean Services Ltd", "sector": "Financials", "cap": "Small"},
]


# ---------------------------------------------------------------------------
# Default screener top-50 (initial watchlist + discovery pool)
# ---------------------------------------------------------------------------
DEFAULT_WATCHLIST: List[str] = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "BHARTIARTL", "SBIN", "LT", "ITC", "HINDUNILVR",
    "BAJFINANCE", "MARUTI", "HCLTECH", "SUNPHARMA", "TITAN",
    "KOTAKBANK", "WIPRO", "AXISBANK", "ADANIENT", "M&M",
]

DISCOVERY_POOL: List[str] = [
    "TATASTEEL", "JSWSTEEL", "TRENT", "ZOMATO", "HAL",
    "BEL", "TATAPOWER", "NTPC", "POWERGRID", "COALINDIA",
    "DLF", "INDIGO", "ADANIPORTS", "BAJAJ-AUTO", "DRREDDY",
    "CIPLA", "NESTLEIND", "ASIANPAINT", "ULTRACEMCO", "HINDALCO",
    "DIVISLAB", "APOLLOHOSP", "EICHERMOT", "HEROMOTOCO", "BRITANNIA",
    "TECHM", "PERSISTENT", "POLYCAB", "DIXON", "SUZLON",
]


# ---------------------------------------------------------------------------
# Lookup helpers
# ---------------------------------------------------------------------------
_SYMBOL_INDEX = {s["symbol"]: s for s in NSE_UNIVERSE}


_ALIASES = {"TATAMOTORS": "TMPV", "GMRINFRA": "GMRAIRPORT", "CENTURYTEX": "ABREL",
            "JIOFINANCE": "JIOFIN", "ETERNAL": "ZOMATO"}


def lookup_stock(symbol: str) -> Dict[str, str] | None:
    """Return stock info from local universe or None (old symbols map to new)."""
    s = symbol.upper().strip()
    return _SYMBOL_INDEX.get(_ALIASES.get(s, s))


def same_sector(symbol: str) -> List[Dict[str, str]]:
    """All universe stocks sharing this stock's sector (excluding itself)."""
    me = lookup_stock(symbol)
    if not me:
        return []
    return [s for s in NSE_UNIVERSE if s["sector"] == me["sector"] and s["symbol"] != me["symbol"]]


def search_local(query: str, max_results: int = 10) -> List[Dict[str, str]]:
    """Instant local search against the curated NSE universe."""
    q = query.strip().upper()
    if not q:
        return NSE_UNIVERSE[:max_results]

    # Exact symbol match first
    exact = lookup_stock(q)
    if exact:
        rest = [s for s in NSE_UNIVERSE if s is not exact and (s["symbol"].startswith(q) or q in s["name"].upper())]
        return [exact] + rest[: max_results - 1]

    matches = []
    for s in NSE_UNIVERSE:
        if (q in s["symbol"]
                or q in s["name"].upper()
                or q in s["sector"].upper()):
            matches.append(s)
            if len(matches) >= max_results:
                break
    return matches


def get_all_symbols() -> List[str]:
    """Return all symbols in the universe."""
    return [s["symbol"] for s in NSE_UNIVERSE]
