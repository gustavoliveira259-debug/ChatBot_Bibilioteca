"""
actions.py — Custom Actions do Chatbot de Biblioteca
=====================================================
Responsável por consultar a Open Library API e retornar
resultados formatados ao usuário.

API utilizada: https://openlibrary.org/search.json
"""

import logging
import requests

from typing import Any, Text, Dict, List
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

# ----------------------------------------------------------
# Configuração de logging
# ----------------------------------------------------------
logger = logging.getLogger(__name__)

# ----------------------------------------------------------
# Constantes globais
# ----------------------------------------------------------
OPEN_LIBRARY_URL = "https://openlibrary.org/search.json"
MAX_RESULTADOS = 5          # Limite de livros exibidos por busca
TIMEOUT_SEGUNDOS = 8        # Timeout máximo para a requisição HTTP


# ==============================================================
# Função utilitária: formatar livros retornados pela API
# ==============================================================
def formatar_livros(docs: List[Dict]) -> str:
    """
    Recebe a lista de documentos retornados pela Open Library API
    e formata até MAX_RESULTADOS livros de forma legível.

    Args:
        docs: Lista de dicionários com dados dos livros.

    Returns:
        String formatada com os livros encontrados.
    """
    resultados = []

    for i, livro in enumerate(docs[:MAX_RESULTADOS], start=1):
        # Título do livro (obrigatório)
        titulo = livro.get("title", "Título não disponível")

        # Autores (pode ser uma lista)
        autores = livro.get("author_name", [])
        autor_str = ", ".join(autores[:2]) if autores else "Autor desconhecido"

        # Primeiro ano de publicação
        ano = livro.get("first_publish_year", "Ano desconhecido")

        resultados.append(f"{i}. 📖 *{titulo}*\n   ✍️ {autor_str} | 📅 {ano}")

    return "\n\n".join(resultados)


# ==============================================================
# Função utilitária: realizar a requisição à Open Library
# ==============================================================
def buscar_na_api(params: Dict[str, str]) -> Dict:
    """
    Realiza a requisição GET à Open Library API com os parâmetros
    informados e retorna o JSON da resposta.

    Args:
        params: Dicionário com os parâmetros de busca (q, author, subject).

    Returns:
        Dicionário com a resposta JSON da API.

    Raises:
        requests.exceptions.Timeout: Se a requisição ultrapassar o timeout.
        requests.exceptions.ConnectionError: Se houver falha de conexão.
        requests.exceptions.RequestException: Para outros erros HTTP.
    """
    resposta = requests.get(
        OPEN_LIBRARY_URL,
        params={**params, "limit": MAX_RESULTADOS, "lang": "pt"},
        timeout=TIMEOUT_SEGUNDOS,
    )
    resposta.raise_for_status()  # Lança exceção para status 4xx/5xx
    return resposta.json()


# ==============================================================
# Action: Buscar livros por TÍTULO
# ==============================================================
class ActionBuscarPorTitulo(Action):
    """
    Busca livros na Open Library usando o título fornecido pelo usuário.
    O título é extraído do slot 'titulo'.
    """

    def name(self) -> Text:
        return "action_buscar_por_titulo"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:

        # Recupera o slot 'titulo' preenchido pelo NLU
        titulo = tracker.get_slot("titulo")

        if not titulo:
            dispatcher.utter_message(
                text="🔍 Por favor, informe o título do livro que deseja buscar."
            )
            return []

        logger.info(f"[action_buscar_por_titulo] Buscando título: '{titulo}'")

        try:
            # Parâmetro 'title' filtra especificamente pelo título
            dados = buscar_na_api({"title": titulo})
            docs = dados.get("docs", [])

            if not docs:
                dispatcher.utter_message(
                    text=f"😕 Nenhum livro encontrado com o título *{titulo}*.\n"
                         "Tente verificar a grafia ou buscar por autor/assunto."
                )
            else:
                total = dados.get("numFound", len(docs))
                livros_formatados = formatar_livros(docs)
                dispatcher.utter_message(
                    text=(
                        f"📚 Encontrei **{total}** resultado(s) para o título *{titulo}*.\n"
                        f"Exibindo os {min(MAX_RESULTADOS, len(docs))} primeiros:\n\n"
                        f"{livros_formatados}"
                    )
                )

        except requests.exceptions.Timeout:
            logger.error("[action_buscar_por_titulo] Timeout ao acessar a API.")
            dispatcher.utter_message(
                text="⏱️ A busca demorou demais para responder. Tente novamente em instantes."
            )

        except requests.exceptions.ConnectionError:
            logger.error("[action_buscar_por_titulo] Falha de conexão com a API.")
            dispatcher.utter_message(
                text="🔌 Não foi possível conectar ao serviço de busca. Verifique sua conexão."
            )

        except requests.exceptions.RequestException as e:
            logger.error(f"[action_buscar_por_titulo] Erro na requisição: {e}")
            dispatcher.utter_message(
                text="❌ Ocorreu um erro ao buscar os livros. Tente novamente mais tarde."
            )

        # Limpa o slot após a busca para permitir novas pesquisas
        return [SlotSet("titulo", None)]


# ==============================================================
# Action: Buscar livros por AUTOR
# ==============================================================
class ActionBuscarPorAutor(Action):
    """
    Busca livros na Open Library usando o nome do autor fornecido
    pelo usuário. O autor é extraído do slot 'autor'.
    """

    def name(self) -> Text:
        return "action_buscar_por_autor"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:

        # Recupera o slot 'autor' preenchido pelo NLU
        autor = tracker.get_slot("autor")

        if not autor:
            dispatcher.utter_message(
                text="✍️ Por favor, informe o nome do autor que deseja pesquisar."
            )
            return []

        logger.info(f"[action_buscar_por_autor] Buscando autor: '{autor}'")

        try:
            # Parâmetro 'author' filtra especificamente pelo nome do autor
            dados = buscar_na_api({"author": autor})
            docs = dados.get("docs", [])

            if not docs:
                dispatcher.utter_message(
                    text=f"😕 Nenhum livro encontrado para o autor *{autor}*.\n"
                         "Verifique se o nome está correto e tente novamente."
                )
            else:
                total = dados.get("numFound", len(docs))
                livros_formatados = formatar_livros(docs)
                dispatcher.utter_message(
                    text=(
                        f"📚 Encontrei **{total}** livro(s) do autor *{autor}*.\n"
                        f"Exibindo os {min(MAX_RESULTADOS, len(docs))} primeiros:\n\n"
                        f"{livros_formatados}"
                    )
                )

        except requests.exceptions.Timeout:
            logger.error("[action_buscar_por_autor] Timeout ao acessar a API.")
            dispatcher.utter_message(
                text="⏱️ A busca demorou demais para responder. Tente novamente em instantes."
            )

        except requests.exceptions.ConnectionError:
            logger.error("[action_buscar_por_autor] Falha de conexão com a API.")
            dispatcher.utter_message(
                text="🔌 Não foi possível conectar ao serviço de busca. Verifique sua conexão."
            )

        except requests.exceptions.RequestException as e:
            logger.error(f"[action_buscar_por_autor] Erro na requisição: {e}")
            dispatcher.utter_message(
                text="❌ Ocorreu um erro ao buscar os livros. Tente novamente mais tarde."
            )

        # Limpa o slot após a busca
        return [SlotSet("autor", None)]


# ==============================================================
# Action: Buscar livros por ASSUNTO
# ==============================================================
class ActionBuscarPorAssunto(Action):
    """
    Busca livros na Open Library usando o assunto/tema/gênero
    fornecido pelo usuário. O assunto é extraído do slot 'assunto'.
    """

    def name(self) -> Text:
        return "action_buscar_por_assunto"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:

        # Recupera o slot 'assunto' preenchido pelo NLU
        assunto = tracker.get_slot("assunto")

        if not assunto:
            dispatcher.utter_message(
                text="🔍 Por favor, informe o assunto ou gênero que deseja pesquisar."
            )
            return []

        logger.info(f"[action_buscar_por_assunto] Buscando assunto: '{assunto}'")

        try:
            # Parâmetro 'subject' filtra por assunto/gênero
            dados = buscar_na_api({"subject": assunto})
            docs = dados.get("docs", [])

            if not docs:
                # Tenta busca mais abrangente com 'q' caso 'subject' não retorne
                logger.info(f"[action_buscar_por_assunto] Nenhum resultado com 'subject', tentando 'q'.")
                dados = buscar_na_api({"q": assunto})
                docs = dados.get("docs", [])

            if not docs:
                dispatcher.utter_message(
                    text=f"😕 Nenhum livro encontrado sobre *{assunto}*.\n"
                         "Tente um assunto diferente ou mais genérico."
                )
            else:
                total = dados.get("numFound", len(docs))
                livros_formatados = formatar_livros(docs)
                dispatcher.utter_message(
                    text=(
                        f"📚 Encontrei **{total}** livro(s) sobre *{assunto}*.\n"
                        f"Exibindo os {min(MAX_RESULTADOS, len(docs))} primeiros:\n\n"
                        f"{livros_formatados}"
                    )
                )

        except requests.exceptions.Timeout:
            logger.error("[action_buscar_por_assunto] Timeout ao acessar a API.")
            dispatcher.utter_message(
                text="⏱️ A busca demorou demais para responder. Tente novamente em instantes."
            )

        except requests.exceptions.ConnectionError:
            logger.error("[action_buscar_por_assunto] Falha de conexão com a API.")
            dispatcher.utter_message(
                text="🔌 Não foi possível conectar ao serviço de busca. Verifique sua conexão."
            )

        except requests.exceptions.RequestException as e:
            logger.error(f"[action_buscar_por_assunto] Erro na requisição: {e}")
            dispatcher.utter_message(
                text="❌ Ocorreu um erro ao buscar os livros. Tente novamente mais tarde."
            )

        # Limpa o slot após a busca
        return [SlotSet("assunto", None)]