from flask import render_template, url_for, request, redirect, Blueprint, jsonify, send_file, g
from datetime import date
from io import StringIO, BytesIO
from pathlib import Path
import pandas as pd
import json
import psycopg2
from flask_httpauth import HTTPBasicAuth
from werkzeug.security import generate_password_hash, check_password_hash

from src.models.repositories.requisicoes_repository import RequisicoesRepository
from src.controllers.requisicao_controller import RequisicaoController

from src.models.settings.db_connection_handler import db_connection_handler
from src.main.server.server import (
    socketio,
    app
)  # Importa socketio do módulo de configuração

base_dir = Path(__file__).resolve().parent
adm_bp = Blueprint("adm_bp", __name__, template_folder=str(base_dir / "templates", ), url_prefix='/adm')

inverter_ordem = False
mostrar_prioridades = True
mostrar_finalizados = False

auth = HTTPBasicAuth()

# Usuários e senhas
usuarios = {
    "admin": generate_password_hash("12345")
}

@auth.verify_password
def verificar_senha(username, password):
    if username in usuarios:
        return check_password_hash(usuarios[username], password)
    return None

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

@adm_bp.route("/")
@adm_bp.route("/index")
@auth.login_required
def index():
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)
    search_query = request.args.get("q", "").strip()

    if search_query:
        data = controller.search(search_query)
    else:
        data = controller.get_all()

    # Especial de aniversários
    themes = [
        (27, 1), # I
        (17, 3), # D
        (16, 4),
        (26, 5),
        (20, 9) # H
    ]

    today = (date.today().day, date.today().month)
    is_special_date = today in themes

    return render_template(
        "index.html",
        data=data,
        inverter_ordem=inverter_ordem,
        mostrar_prioridades=mostrar_prioridades,
        mostrar_finalizados=mostrar_finalizados,
        is_special_date=is_special_date
    )


@adm_bp.route("/registro")
@auth.login_required
def registrar():
    return render_template("registrar_adm.html")

@adm_bp.route("/registro/salvar", methods=["POST"])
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
    return redirect(url_for("adm_bp.index"))

@adm_bp.route("/relatorio")
@auth.login_required
def relatorio():
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)
    data = controller.get_all()
    return render_template(
        "relatorio.html",
        data=data
    )

@adm_bp.route('/download', methods=['GET'])
def download():
    # Aqui você pode aplicar os mesmos filtros da consulta que você aplicou na rota principal
    casos_encerrados = request.args.get('casos_encerrados', 'false') == 'true'
    casos_abertos = request.args.get('casos_abertos', 'false') == 'true'
    desse_mes = request.args.get('desse_mes', 'false') == 'true'
    tres_meses = request.args.get('tres_meses', 'false') == 'true'

    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)

    # Obtém os filtros aplicados
    query_args = [0, 0, 0, 0]
    if casos_encerrados:
        query_args[0] = 1
    elif casos_abertos:
        query_args[1] = 1
    if desse_mes:
        query_args[2] = 1
    elif tres_meses:
        query_args[3] = 1
    
    dados = controller.get_by_query(query_args)

    # Definir as colunas do relatório
    colunas = ['Setor', 'Descrição', 'Comentários', 'Prioridade', 'Status', 'Data de Emissão', 'Data de Finalização', 'Requerente', 'Serviços']
    
    # Extrair apenas os dados relevantes
    dados_para_df = [row[1:10] for row in dados['body']]

    # Criar um DataFrame do Pandas
    df = pd.DataFrame(dados_para_df, columns=colunas)

    # Criar um buffer de memória para salvar o arquivo Excel
    excel_buffer = BytesIO()

    # Salvar o DataFrame no buffer em formato Excel
    # O index=False evita que o índice do DataFrame seja salvo como uma coluna
    df.to_excel(excel_buffer, index=False, engine='openpyxl')

    # Voltar o cursor para o início do buffer
    excel_buffer.seek(0)

    # Enviar o arquivo para o usuário
    return send_file(
        excel_buffer,
        as_attachment=True,
        download_name='relatorio_requisicoes.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


@adm_bp.route("/gerenciar/<id>")
@auth.login_required
def edit_registro(id):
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

    servicos_salvos = data['body']['servicos'].split(",") if data['body']['servicos'] else []

    return render_template("edit.html", data=data, comentarios=comentarios, servicos_salvos=servicos_salvos)


@adm_bp.route("/edicao/salvar/<id>", methods=["POST"])
def edit_salvar_registro(id):
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)

    description = request.form.get("description")
    nome_requisitante = request.form.get("nome_requisitante")
    priority = request.form.get("priority")
    status = request.form.get("status")
    data_conclusao = request.form.get('data_conclusao')
    servicos = request.form.getlist("servicos")
    servicos_str = ",".join(servicos)

    if priority == "1":
        if status == "A analisar":
            status = "Vizualizado"
    
    data = controller.update_infos(id, description, priority, status, data_conclusao, servicos_str, nome_requisitante)
    
    socketio.emit("update")
    return redirect(url_for("adm_bp.find_registro", id=id))


@adm_bp.route("/finalizar/<id>", methods=["GET", "POST"])
def finalizar_registro(id):
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)

    data = controller.finalizar(id)
    socketio.emit("update")
    return redirect(url_for("adm_bp.index"))


@adm_bp.route("/atualizar_lista", methods=["GET"])
def atualizar_lista():
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)

    # Parametros de busca
    inverter_ordem = request.args.get("inverter_ordem", "false") == "true"
    mostrar_prioridades = request.args.get("mostrar_prioridades", "false") == "true"
    mostrar_finalizados = request.args.get("mostrar_finalizados", "false") == "true"
    termo_busca = request.args.get("q", "").strip()

    # Obter dados do banco, com ou sem busca
    if termo_busca:
        data = controller.search(termo_busca)
    else:
        data = controller.get_all()

    if len(data["body"]) > 1:
        # Filtrar dados com base no status
        filtered_data = [
            item for item in data["body"] if mostrar_finalizados or item['status'] != "Finalizado"
        ]

        # Filtrar dados com base na prioridade, ordena com prioridade 1 primeiro
        if mostrar_prioridades:
            filtered_data.sort(key=lambda x: 0 if x['priority'] == 1 else 1)

        # Ordenar os dados filtrados
        sorted_data = filtered_data
        if inverter_ordem:
            sorted_data.reverse()
        return jsonify({"body": sorted_data})
    return jsonify({"body": data["body"]})

@adm_bp.route("/delete/<id>", methods=["GET", "DELETE"])
def delete_registro(id):
    print(f"Tentando deletar ID: {id}")
    connection = get_db_connection()
    if connection is None:
        return "Erro ao conectar ao banco de dados.", 500
    
    repository = RequisicoesRepository(connection)
    controller = RequisicaoController(repository)
    controller.delete_by_id(id)
    socketio.emit("update")
    return redirect(url_for("adm_bp.index"))

@adm_bp.route("/update_request/<int:request_id>", methods=["POST", "PUT"])
def update_request(request_id):
    # Código para atualizar a requisição no banco de dados
    data = {"request_id": request_id, "new_data": "updated"}
    socketio.emit("update", data)
    return "Update successful"