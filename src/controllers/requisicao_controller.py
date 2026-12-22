import uuid
from datetime import datetime, date
from typing import Dict


class RequisicaoController:
    def __init__(self, repository) -> None:
        self.__repository = repository

    def create(self, body) -> Dict:
        try:
            id = str(uuid.uuid4())
            data_atual = datetime.today().strftime("%m-%d-%Y")
            data_end = None
            status = "A analisar"
            
            if body["data_conclusao"]:
                data_end = data_atual
                status = "Finalizado"

            requisition_infos = {
                "id": id,
                "setor": body["setor"],
                "description": body["description"],
                "priority": body["prioridade"],
                "status": status,
                "data_emissao": data_atual,
                "data_conclusao": data_end,
                "nome_requisitante": body["nome_requisitante"],
                "servicos": body["servicos"],
            }
            self.__repository.registry_requisition(requisition_infos)

            return {
                "body": {
                    "id": id,
                },
                "status": 200,
            }
        except Exception as e:
            return {"body": {"error": e}, "status": 400}

    def get_all(self) -> Dict:
        try:
            data = self.__repository.get_all_requisitions()
            data_formatada = []
            for item in data:
                # Formatar data_emissao (assumindo que sempre existe e é date)
                data_emissao_formatada = datetime.strptime(str(item[6]), "%Y-%m-%d").strftime("%d-%m-%Y")

                # Formatar data_conclusao só se não for None
                if item[7] is not None:
                    data_conclusao_formatada = datetime.strptime(str(item[7]), "%Y-%m-%d").strftime("%d-%m-%Y")
                else:
                    data_conclusao_formatada = None
                content = {
                    "id": item[0],
                    "setor": item[1],
                    "description": item[2],
                    "comments": item[3],
                    "priority": item[4],
                    "status": item[5],
                    "data_emissao": data_emissao_formatada,
                    "data_conclusao": data_conclusao_formatada,
                    "nome_requisitante": item[8],
                    "servicos": item[9],
                }
                data_formatada.append(content)
            return {"body": data_formatada, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}

    def get_all_undone(self) -> Dict:
        try:
            data = self.__repository.get_all_undone_requisitions()
            data_formatada = []
            for item in data:
                # Formatar data_emissao (assumindo que sempre existe e é date)
                data_emissao_formatada = datetime.strptime(str(item[6]), "%Y-%m-%d").strftime("%d-%m-%Y")
                content = {
                    "id": item[0],
                    "setor": item[1],
                    "description": item[2],
                    "comments": item[3],
                    "priority": item[4],
                    "status": item[5],
                    "data_emissao": data_emissao_formatada,
                    "nome_requisitante": item[8],
                    "servicos": item[9],
                }
                data_formatada.append(content)
            return {"body": data_formatada, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}

    def get_one(self, id) -> Dict:
        try:
            data = self.__repository.get_one_requisition(id)
            # Formatar data_emissao (assumindo que sempre existe e é date)
            data_emissao_formatada = datetime.strptime(str(data[6]), "%Y-%m-%d").strftime("%d-%m-%Y")

            # Formatar data_conclusao só se não for None
            if data[7] is not None:
                data_conclusao_formatada = datetime.strptime(str(data[7]), "%Y-%m-%d").strftime("%d-%m-%Y")
            else:
                data_conclusao_formatada = None
            data_formatada = {
                "id": data[0],
                "setor": data[1],
                "description": data[2],
                "comments": data[3],
                "priority": data[4],
                "status": data[5],
                "data_emissao": data_emissao_formatada,
                "data_conclusao": data_conclusao_formatada,
                "nome_requisitante": data[8],
                "servicos": data[9],
            }
            return {"body": data_formatada, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}
        
    def search(self, term):
        try:
            data = self.__repository.search(term)
            data_formatada = []
            for item in data:
                # Formatar data_emissao (assumindo que sempre existe e é date)
                data_emissao_formatada = datetime.strptime(str(item[6]), "%Y-%m-%d").strftime("%d-%m-%Y")

                # Formatar data_conclusao só se não for None
                if item[7] is not None:
                    data_conclusao_formatada = datetime.strptime(str(item[7]), "%Y-%m-%d").strftime("%d-%m-%Y")
                else:
                    data_conclusao_formatada = None
                content = {
                    "id": item[0],
                    "setor": item[1],
                    "description": item[2],
                    "comments": item[3],
                    "priority": item[4],
                    "status": item[5],
                    "data_emissao": data_emissao_formatada,
                    "data_conclusao": data_conclusao_formatada,
                    "nome_requisitante": item[8],
                    "servicos": item[9],
                }
                data_formatada.append(content)
            return {"body": data_formatada, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}

    def update_comments(self, id, comment) -> Dict:
        try:
            data = self.__repository.set_comments_requisition(id, comment)
            return {"body": data, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}

    def update_infos(self, id, description, propriety, status, data_conclusao, servicos, nome_requisitante) -> Dict:
        try:
            if data_conclusao is not None and status != "Finalizado":
                data_conclusao = None
            if data_conclusao is None and status == "Finalizado":
                data_conclusao = datetime.today().strftime("%m-%d-%Y")
            self.__repository.edit_requisition(id, description, propriety, status, data_conclusao, servicos, nome_requisitante)
            data = id
            return {"body": data, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}

    def finalizar(self, id) -> Dict:
        try:
            data_atual = datetime.today().strftime("%m-%d-%Y")
            self.__repository.finalizar_requisition(id, data_atual)
            data = id
            return {"body": data, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}
        

    def get_by_query(self, query_args) -> Dict:
        try:
            query = "SELECT * FROM requisicoes WHERE 1=1"

            if query_args[0] == 1:
                # Requisições finalizadas
                query += " AND status = 'Finalizado'"
            elif query_args[1] == 1:
                # Requisições abertas
                query += " AND status != 'Finalizado'"
            if query_args[2] == 1:
                # Deste mês
                query += " AND data_emissao >= DATE_TRUNC('month', NOW())"
            elif query_args[3] == 1:
                # Dos últimos três meses
                query += " AND data_emissao >= NOW() - INTERVAL '3 months'"

            data = self.__repository.get_custom_query(query)

            return {"body": data, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}

    def delete_by_id(self, id):
        try:
            self.__repository.delete_request(id)
            return {"body": True, "status": 200}
        except Exception as e:
            return {"body": {"error": e}, "status": 400}