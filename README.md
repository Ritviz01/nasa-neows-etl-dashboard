🚀 NASA Near-Earth Objects (NEO) Tracker & Live Analytics DashboardWhat is this project in one line?This app talks directly to NASA, collects live information about asteroids flying close to Earth, cleans up the messy data, saves it safely in a cloud database (Neon PostgreSQL), and displays it on a live interactive website with charts and tables.🌍 Why Did We Build This? (The Big Picture)Every day, thousands of space rocks (called Near-Earth Objects or NEOs) pass near our planet. NASA tracks all of them and shares this information publicly through an API.However, raw data straight from NASA looks like a giant, complicated puzzle (deeply nested JSON). You cannot easily read it or make charts from it right away.So, we built an automated ETL Pipeline + Web Dashboard:E — Extract: Ask NASA for asteroid data between two dates (up to 7 days per feed request).T — Transform (Clean): Pick out the important facts (name, size, speed, distance from Earth, danger status), fix missing or messy values, and remove duplicates.L — Load: Save the clean data into a cloud database (Neon PostgreSQL) without ever creating duplicate rows.Visualize: Show everything on a clean web page where anyone can pick new dates, click "Sync from NASA", and watch the numbers, charts, and tables update live!🧠 Simple Dictionary (Key Words Explained)WordWhat It Means in Simple EnglishNASA NeoWs APINear-Earth Object Web Service — NASA's official data door that gives live info on asteroids passing near Earth.NEONear-Earth Object — Any asteroid or comet whose path brings it close to Earth's orbit.JPLJet Propulsion Laboratory — NASA's center that tracks spacecraft and asteroid paths. Every asteroid in our table has a link to its official JPL page.ETLExtract, Transform, Load — Taking raw data from a source, cleaning it up, and storing it neatly in a database.Idempotent UpsertA smart save rule (INSERT ... ON CONFLICT DO UPDATE). If you fetch the same asteroid on the same date twice, the database updates the existing row instead of creating a duplicate copy.Neon PostgreSQLOur cloud database where all clean asteroid records and pipeline logs live safely.FlaskA lightweight Python tool used to build the web server and connect our database to the HTML dashboard.VercelA cloud hosting platform where we deploy the web app so others can open it in a browser.🔄 How Everything Works Together (Step-by-Step Flow)[ You on the Web Dashboard ]
       │
       │  1. Pick Start Date & End Date (<= 7 days), then click "Sync from NASA"
       ▼
[ Flask Web Server (app.py) ]
       │
       │  2. Validates dates & calls the ETL script (src/nasa_etl.py)
       ▼
[ NASA NeoWs API ] ──(3. Sends raw JSON data)──► [ Python Cleaner (nasa_etl.py) ]
                                                        │
                                                        │  4. Cleans numbers, names,
                                                        │     and deduplicates records
                                                        ▼
                                            [ Neon Cloud Database ]
                                             ├── ops.fetch_runs (Logs every run)
                                             └── analytics.near_earth_objects (Clean data)
                                                        │
                                                        │  5. Sends fresh data back
                                                        ▼
                                            [ Live Charts & Tables on Screen ]
📂 What Each File in This Folder Doesnasa-neows-etl-dashboard/
├── app.py                  # The brain of the website (routes, DB queries, sync trigger)
├── requirements.txt        # List of Python libraries needed to run this project
├── vercel.json             # Routing rules so Vercel sends requests to Flask
├── .env                    # Secret keys & database passwords (NEVER uploaded to GitHub)
├── .gitignore              # Tells Git which secret/temporary files to ignore
├── README.md               # Project guide and documentation
├── api/
│   └── index.py            # Entry point used by Vercel to run the Flask app
├── sql/
│   └── 01_init_nasa.sql    # Blueprint that creates our database schemas and tables
├── src/
│   ├── __init__.py         # Marks 'src' as a Python package
│   └── nasa_etl.py         # Fetches data from NASA, cleans it, and saves it to Neon
└── templates/
    └── index.html          # The visual web page (KPI cards, Chart.js graphs, and tables)
🗄️ How the Database Is OrganizedInside Neon PostgreSQL, we split our work into two neat rooms (schemas):ops.fetch_runs (The Logbook):Every time we pull data from NASA, this table writes down:Which date range was requested (start_date to end_date)How many asteroids were fetched and loaded (fetched_count, loaded_count)Whether it worked (SUCCESS) or failed (FAILED), along with error details and timestamps.analytics.near_earth_objects (The Main Treasure Chest):Stores the clean, ready-to-use asteroid data:neo_id & approach_date (Together, these form the Primary Key so no asteroid on the same date is ever saved twice)neo_name (Clean asteroid name without extra brackets)is_hazardous (YES or No — whether NASA marks it as potentially hazardous)est_diameter_min_m & est_diameter_max_m (Size in meters)velocity_kmh (How fast it is flying in km/h)miss_distance_km (How close it passes to Earth in kilometers)nasa_jpl_url (Direct link to NASA's JPL profile for that asteroid)📊 What You See on the Web DashboardTop Sync Bar: Pick a Start and End date (within NASA's 7-day feed limit), click Sync from NASA, and see the latest sync status (SUCCESS / FAILED and fetched/loaded counts).4 KPI Cards:Total NEOs: Total asteroid approach records stored (COUNT).Hazardous: Number of potentially hazardous asteroids (COUNT WHERE is_hazardous).Peak Velocity: Highest speed (MAX velocity in km/h).Closest Miss: Smallest miss distance from Earth (MIN miss distance in km).2 Interactive Charts (Powered by Chart.js):Asteroids by approach date (Bar Chart): Shows how many asteroids pass by each date (GROUP BY approach_date).Hazardous vs Safe (Donut Chart): Shows the safe vs. hazardous split (GROUP BY is_hazardous) with the safe percentage in the center.Data Tables:NEO table: Shows clean asteroid rows (highlighting hazardous rows) with compact numbers (K/M/B with full value on hover) and a JPL link.Recent fetch runs (ops.fetch_runs): Shows recent pipeline runs and their status.🛠️ How to Run This Project on Your ComputerStep 1: Clone the Repositorygit clone https://github.com/Ritviz01/nasa-neows-etl-dashboard.git
cd nasa-neows-etl-dashboard
Step 2: Create a Virtual Environment & Install Librariespython -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Step 3: Add Your Secret Keys (.env)Create a file named .env in the project root folder and add your NASA API key and Neon PostgreSQL details:NASA_API_KEY=your_nasa_api_key_here

DB_HOST=your_neon_host.aws.neon.tech
DB_PORT=5432
DB_NAME=neondb
DB_USER=neondb_owner
DB_PASSWORD=your_neon_password_here
Step 4: Set Up the Database TablesCopy the SQL code from sql/01_init_nasa.sql and run it inside your Neon SQL Editor. This creates the ops and analytics schemas and tables.Step 5: Run the ETL Pipeline & Start the Website# 1. Load initial data from NASA into Neon
python -m src.nasa_etl

# 2. Start the Flask web server
python app.py
Now open your browser and go to http://127.0.0.1:5000.☁️ Deploying on VercelPush your code to GitHub (making sure .env is ignored via .gitignore).On Vercel, import Ritviz01/nasa-neows-etl-dashboard with Root Directory set to ./ (default).Add all 6 environment variables (NASA_API_KEY, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD) in Vercel Project Settings.Click Deploy.🔮 Future Improvements PlannedAdd automated daily scheduling (GitHub Actions / Cron) so new asteroid data loads automatically every morning.Add search and filter options (e.g., filter only hazardous asteroids or sort by largest diameter).
