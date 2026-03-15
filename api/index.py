from flask import Flask, request, redirect, jsonify
import requests
import os

app = Flask(__name__)

# Leemos las credenciales desde el entorno seguro de Vercel
CLIENT_ID = os.environ.get("CLIENT_ID")
CLIENT_SECRET = os.environ.get("CLIENT_SECRET")

# URL de publicación en Vercel
VERCEL_URL = "https://zntk-box.vercel.app" 
REDIRECT_URI = f"{VERCEL_URL}/callback"

# Almacén temporal en memoria para los tokens
db_temporal = {}

@app.route('/')
def index():
    return """
    <html>
      <head>
        <title>Vincular Kodi - ZNTK</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
      </head>
      <body style="font-family: sans-serif; text-align: center; padding: 40px;">
        <h2>Vincular ZNTK con Kodi</h2>
        <form action="/login">
          <p>Introduce el PIN que aparece en Kodi:</p>
          <input type="text" name="pin" required style="font-size: 24px; text-align: center; width: 150px; padding: 10px;"><br><br>
          <button type="submit" style="font-size: 20px; padding: 10px 20px; background: #0061D5; color: white; border: none; border-radius: 5px;">Vincular</button>
        </form>
      </body>
    </html>
    """

@app.route('/login')
def login():
    pin = request.args.get('pin')
    if not pin: return "Falta el PIN", 400
    
    # Redirigimos a Box, pasando el PIN en el parámetro oculto 'state'
    url = f"https://account.box.com/api/oauth2/authorize?response_type=code&client_id={CLIENT_ID}&redirect_uri={REDIRECT_URI}&state={pin}"
    return redirect(url)

@app.route('/callback')
def callback():
    code = request.args.get('code')
    pin = request.args.get('state') # Recuperamos el PIN de vuelta
    
    if not code or not pin: return "Error en la autorización", 400

    # Intercambiamos el código por los tokens
    data = {
        'grant_type': 'authorization_code',
        'code': code,
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET
    }
    resp = requests.post("https://api.box.com/oauth2/token", data=data)
    
    if resp.status_code == 200:
        db_temporal[pin] = resp.json() # Guardamos los tokens asociados al PIN
        return "<h2 style='text-align:center; padding:50px; color: green;'>¡ZNTK vinculada con éxito!<br>Ya puedes volver a Kodi.</h2>"
    else:
        return f"Error de Box: {resp.text}", 400

@app.route('/poll')
def poll():
    pin = request.args.get('pin')
    # Kodi preguntará por aquí si los tokens ya están listos
    if pin in db_temporal:
        tokens = db_temporal.pop(pin) # Los extraemos y borramos de la memoria
        return jsonify({"status": "ok", "tokens": tokens})
    return jsonify({"status": "pending"})

@app.route('/refresh', methods=['POST'])
def refresh():
    # Kodi nos enviará el refresh_token
    data_in = request.get_json()
    if not data_in or 'refresh_token' not in data_in:
        return jsonify({"error": "Falta el refresh_token"}), 400

    # Vercel pone las credenciales secretas
    data_out = {
        'grant_type': 'refresh_token',
        'refresh_token': data_in['refresh_token'],
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET
    }
    
    # Vercel habla con Box
    resp = requests.post("https://api.box.com/oauth2/token", data=data_out)
    
    # Vercel le devuelve el resultado a Kodi
    if resp.status_code == 200:
        return jsonify(resp.json())
    else:
        return jsonify({"error": "Fallo en Box", "details": resp.text}), resp.status_code
