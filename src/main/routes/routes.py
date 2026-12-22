from flask import render_template, url_for, request, redirect, Blueprint, jsonify, send_file, g
from pathlib import Path
import json
import psycopg2

from src.models.repositories.requisicoes_repository import RequisicoesRepository
from src.controllers.requisicao_controller import RequisicaoController

from src.models.settings.db_connection_handler import db_connection_handler
from src.main.server.server import (
    socketio,
    app
)  # Importa socketio do módulo de configuração

base_dir = Path(__file__).resolve().parent
main_bp = Blueprint("main_bp", __name__, template_folder=str(base_dir / "templates"))

inverter_ordem = False
mostrar_prioridades = True
mostrar_finalizados = False

# Função para conectar ao banco de dados
def get_db_connection():
    if 'db_conn' not in g:
        try:
            conn_string = db_connection_handler.get_connection_string()
            g.db_conn = psycopg2.connect(conn_string)
            print("Conexão ao banco PostgreSQL estabelecida para a requisição.")
        except Exception as e:
            print(f"Erro ao conectar no banco: {e}")
            g.db_conn = None
    return g.db_conn

# Função para fechar a conexão no final de cada requisição
@app.teardown_appcontext
def close_db_connection(e=None):
    db_conn = g.pop('db_conn', None)
    if db_conn is not None:
        db_conn.close()
        print("Conexão com o banco fechada.")

@main_bp.route("/")
@main_bp.route("/index")
def index():
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)
    data = controller.get_all_undone()
    return render_template(
        "requisicoes_view_global.html",
        data=data
    )


@main_bp.route("/registro")
def registrar():
    return render_template("registrar.html")

@main_bp.route("/registro/salvar", methods=["POST"])
def salvar_registro():
    # Obtém os dados via POST
    setor = request.form.get("setor")
    description = request.form.get("description")
    nome_requisitante = request.form.get("nome_requisitante")
    prioridade = request.form.get("prioridade")
    concluido = request.form.get("concluido")
    servicos = request.form.getlist("servicos")
    
    if concluido == "True":
        concluido = True
    else:
        concluido = False

    servicos_str = ",".join(servicos)

    connection = get_db_connection()
    if connection is None:
       return "Erro ao conectar ao banco de dados.", 500

    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)
    body = {
       "setor": setor,
       "description": description,
       "nome_requisitante": nome_requisitante,
       "prioridade": prioridade,
       "data_conclusao": concluido,
       "servicos": servicos_str
    }
    data = controller.create(body)
    socketio.emit("update")
    return redirect(url_for("main_bp.index"))


@main_bp.route("/ver/<id>")
def find_registro(id):
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)

    data = controller.get_one(id)
    comentarios = []
    try:
        comentarios = json.loads(data["body"]["comments"])
    except Exception as e:
        print(e)

    return render_template("view.html", data=data, comentarios=comentarios)


@main_bp.route("/adicionar_comentario", methods=["POST"])
def adicionar_comentario():
    # Recebe os dados enviados via POST
    data = request.get_json()

    # Extrai o comentário e dados adicionais
    comment = data.get("comment")
    remetente = data.get("remetente")
    id = data.get("dados")

    # Se não houver um remetente ele adiciona 'guess'
    if remetente == '':
        remetente = 'guess'

    # Formata a mensagem com o nome do remetente
    comentario_formated = f'[{remetente}]: {comment}'

    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)
    response_data = controller.update_comments(id, comentario_formated)
    socket_data = {"comment": comment, "remetente": remetente}
    socketio.emit("update", socket_data)
    return jsonify({"comment": comment, "remetente": remetente})