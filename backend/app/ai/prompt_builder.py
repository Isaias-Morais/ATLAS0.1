import hashlib
import os
import time
from dataclasses import dataclass

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


class PromptBuilder:
    def __init__(self, *nomes_arquivos):
        if not nomes_arquivos:
            raise ValueError("PromptBuilder exige ao menos um arquivo de instruções.")
        self.nomes_arquivos = nomes_arquivos
        self.cache = {}

    def carregar_md(self, nome_arquivo: str, ttl_segundos: int = 10) -> str:
        # Pega o timestamp atual (em segundos) para controlar o tempo de validade do cache
        agora = time.time()

        # 1. VERIFICAÇÃO RÁPIDA (Cache em memória por tempo / TTL):

        # Se o arquivo já está no cache, evita até mesmo acessar o disco (HD/SSD)
        if nome_arquivo in self.cache:
            conteudo, ultima_verificacao, mtime_salvo = self.cache[nome_arquivo]

            # Se ainda não passaram os 'ttl_segundos' desde a última checagem, devolve direto da memória
            if agora - ultima_verificacao < ttl_segundos:
                return conteudo

        # Monta o caminho completo e consulta no sistema operacional a data/hora da última modificação (mtime)
        caminho = os.path.join(BASE_DIR, nome_arquivo)
        mtime_atual = os.path.getmtime(caminho)

        # 2. VERIFICAÇÃO DE MODIFICAÇÃO (Cache por data de alteração):

        # O tempo (TTL) expirou, mas se a data de modificação do arquivo no disco continua igual,
        # significa que ninguém editou o arquivo. Reaproveita o texto e apenas renova o relógio ('agora')
        if nome_arquivo in self.cache and self.cache[nome_arquivo][2] == mtime_atual:
            conteudo = self.cache[nome_arquivo][0]
            self.cache[nome_arquivo] = (conteudo, agora, mtime_atual)
            return conteudo

        # 3. LEITURA DO DISCO (Cache Miss ou Arquivo Alterado):

        # Se é a primeira vez ou se o arquivo foi editado, lê o conteúdo atualizado do disco
        with open(caminho, "r", encoding="utf-8") as f:
            conteudo = f.read()

        if not conteudo.strip():
            raise ValueError(f"Arquivo de instruções '{nome_arquivo}' está vazio.")

        # Salva no cache a tupla: (texto do arquivo, hora da checagem, data de modificação do arquivo)
        self.cache[nome_arquivo] = (conteudo, agora, mtime_atual)

        return conteudo

    def create_snapshot(self):
        # Lista que vai guardar o conteúdo formatado de cada arquivo Markdown
        instrucoes = []

        # Percorre todos os arquivos configurados para o agente
        for nome_arquivo in self.nomes_arquivos:
            # Carrega o texto do arquivo (aproveitando o sistema de cache)
            conteudo = self.carregar_md(nome_arquivo)

            # Adiciona um cabeçalho identificando de qual arquivo veio aquele trecho
            instrucoes.append(
                f"# Documento: {nome_arquivo}\n\n{conteudo}"
            )

        # Junta todos os documentos em um único texto grande, separados por uma linha divisória (---)
        instrucoes_completas = "\n\n---\n\n".join(instrucoes)

        # Gera um hash SHA-256 único baseado no texto final; se uma vírgula mudar em qualquer
        # arquivo, esse código muda — funciona como uma "impressão digital" da versão atual
        version = hashlib.sha256(
            instrucoes_completas.encode("utf-8")
        ).hexdigest()

        # Empacota as instruções consolidadas e o identificador de versão no objeto de snapshot
        agente_snap = AgenteSnapshot(
            instructions=instrucoes_completas,
            version=version
        )

        return agente_snap




#cria classe q serve para armazena dados
@dataclass(frozen=True)
class AgenteSnapshot:
    instructions: str
    version:str




