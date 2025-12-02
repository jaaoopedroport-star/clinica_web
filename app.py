from flask import Flask, render_template, request, redirect, url_for, flash, send_file
import sqlite3
from contextlib import closing
from werkzeug.utils import secure_filename
from docx import Document
import io
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'pacientes.db')

app = Flask(__name__)
app.secret_key = 'troque_esta_chave_por_uma_aleatoria_em_producao'  # para flash messages


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        c = conn.cursor()
        c.execute("""CREATE TABLE IF NOT EXISTS pacientes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    idade INTEGER NOT NULL,
                    telefone TEXT
                )""")
        conn.commit()

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/adicionar', methods=['GET', 'POST'])
def adicionar():
    if request.method == 'POST':
        nome = request.form.get('nome', '').strip()
        idade = request.form.get('idade', '').strip()
        telefone = request.form.get('telefone', '').strip()

        # Validações básicas
        if not nome:
            flash('Nome é obrigatório.', 'danger')
            return redirect(url_for('adicionar'))
        try:
            idade_int = int(idade)
            if idade_int < 0:
                raise ValueError()
        except ValueError:
            flash('Idade inválida. Informe um número inteiro não-negativo.', 'danger')
            return redirect(url_for('adicionar'))

        with closing(get_db_connection()) as conn:
            c = conn.cursor()
            c.execute("INSERT INTO pacientes (nome, idade, telefone) VALUES (?, ?, ?)",
                      (nome, idade_int, telefone))
            conn.commit()
        flash('Paciente cadastrado com sucesso!', 'success')
        return redirect(url_for('listar'))

    return render_template('add.html')

@app.route('/listar')
def listar():
    with closing(get_db_connection()) as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM pacientes ORDER BY id ASC")
        pacientes = c.fetchall()
    return render_template('list.html', pacientes=pacientes)

@app.route('/buscar', methods=['GET'])
def buscar():
    q = request.args.get('q', '').strip()
    resultados = []
    if q:
        with closing(get_db_connection()) as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM pacientes WHERE LOWER(nome) = LOWER(?)", (q,))
            resultados = c.fetchall()
    return render_template('list.html', pacientes=resultados, query=q)

@app.route('/estatisticas')
def estatisticas():
    with closing(get_db_connection()) as conn:
        c = conn.cursor()
        c.execute("SELECT COUNT(*) as total, AVG(idade) as media FROM pacientes")
        row = c.fetchone()
        total = row[0] if row else 0
        media = row[1] if row and row[1] is not None else 0

        c.execute("SELECT nome, idade FROM pacientes ORDER BY idade ASC LIMIT 1")
        novo = c.fetchone()
        c.execute("SELECT nome, idade FROM pacientes ORDER BY idade DESC LIMIT 1")
        velho = c.fetchone()

    return render_template('stats.html',
                           total=total,
                           media=round(media, 2) if media else 0,
                           mais_novo=novo,
                           mais_velho=velho)

@app.route('/export_docx')
def export_docx():
    # Gera um .docx em memória com a lista de pacientes
    doc = Document()
    doc.add_heading('Relatório - Pacientes Cadastrados', level=1)

    with closing(get_db_connection()) as conn:
        c = conn.cursor()
        c.execute("SELECT nome, idade, telefone FROM pacientes ORDER BY id ASC")
        pacientes = c.fetchall()

    if not pacientes:
        doc.add_paragraph('Nenhum paciente cadastrado.')
    else:
        table = doc.add_table(rows=1, cols=3)
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Nome'
        hdr_cells[1].text = 'Idade'
        hdr_cells[2].text = 'Telefone'
        for p in pacientes:
            row_cells = table.add_row().cells
            row_cells[0].text = str(p[0])
            row_cells[1].text = str(p[1])
            row_cells[2].text = str(p[2] or '')

    # Salvar em buffer e enviar como download
    bio = io.BytesIO()
    doc.save(bio)
    bio.seek(0)
    return send_file(bio, download_name='relatorio_pacientes.docx', as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document')

def create_app():
    init_db()
    return app


