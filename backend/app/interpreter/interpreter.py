import re
import string
import unicodedata
from datetime import datetime, timedelta, time
from backend.app.schemas.command_scherma import CommandSchema


class Interpreter:

    # Tipagem "-> CommandSchema | None" avisa ao PyCharm que o retorno pode ser None
    def interpret(self, text: str) -> CommandSchema | None:
        print(text)
        text = self.comando_de_ativacao(text)
        print("TEXTO INTERPRETADO:", repr(text))

        # Se o texto estiver vazio após limpar, não há comando local
        if not text:
            return None

        # 1. Criar Lembrete
        if text.startswith("criar lembrete "):
            remind_at = self.parse_reminder_datetime(text)
            title = self.extrair_titulos_lembretes(text)

            return CommandSchema(
                type="lembrete",
                action="criar",
                data={
                    "title": title,
                    "remind_at": remind_at
                }
            )

        # 2. Deletar Lembrete
        if text.startswith("deletar lembrete"):
            reminder_id = self.extrair_id_lebrete(text)

            if reminder_id is None:
                raise ValueError("O ID do lembrete é obrigatório.")

            return CommandSchema(
                type="lembrete",
                action="deletar",
                data={
                    "reminder_id": reminder_id
                }
            )

        # 3. Atualizar Lembrete
        if text.startswith("atualizar lembrete"):
            reminder_id = self.extrair_id_lebrete(text)

            if reminder_id is None:
                raise ValueError("O ID do lembrete é obrigatório.")

            title = self.extrair_titulo_atualizacao(texto=text, remider_id=reminder_id)
            texto_limpo = self.limpar_texto_atualicao(texto=text, remider_id=reminder_id)
            hora = self.parse_reminder_datetime(texto_limpo)

            return CommandSchema(
                type="lembrete",
                action="atualizar",
                data={
                    "reminder_id": reminder_id,
                    "title": title,
                    "description": None,
                    "remind_at": hora,
                    "completed": None
                }
            )

        # 4. Listar Lembretes
        if text.startswith("listar lembrete"):
            return CommandSchema(
                type="lembrete",
                action="listar"
            )

        # 5. Tocar Música
        if text.startswith("tocar"):
            musica = self.extrair_musica(text)
            cantor = self.extrair_cantor_musica(text)

            return CommandSchema(
                type="musica",
                action="tocar",
                data={
                    "musica": musica,
                    "artist": cantor
                }
            )

        # Nenhum comando fixo reconhecido (deixa para a IA interpretar)
        return None

    # --- DATA E HORA ---

    def parse_reminder_datetime(self, text: str) -> datetime:
        """Extrai o dia e a hora do texto e monta um datetime completo."""
        dia = self.identificar_dia(text)
        horario_str = self.procurar_horario(text)
        horario_obj = self.transformar_horario(horario_str)

        return self.montar_data_hora(comando=dia, hora=horario_obj)

    def procurar_horario(self, texto: str) -> str | None:
        """Encontra números no formato de hora (ex: '14' ou '14:30')."""
        resultado = re.search(r"\d{1,2}(:\d{1,2})?", texto)
        if not resultado:
            return None
        return resultado.group()

    def transformar_horario(self, texto: str | None) -> time | None:
        """Valida e converte a string de horário para um objeto time()."""
        if not texto:
            return None

        if ':' not in texto:
            hora = int(texto)
            minutos = 0
        else:
            partes = texto.split(':')
            if not partes[0].isdigit() or not partes[1].isdigit():
                return None

            hora = int(partes[0])
            minutos = int(partes[1])

        if hora < 0 or hora > 23 or minutos < 0 or minutos > 59:
            return None

        return time(hour=hora, minute=minutos)

    def identificar_dia(self, texto: str) -> int | None:
        """Retorna quantos dias somar a partir de hoje (0 = hoje, 1 = amanhã, 2 = depois de amanhã)."""
        texto_limpo = Interpreter.texto_formatado(texto)

        if 'depois' in texto_limpo and 'amanha' in texto_limpo:
            return 2
        if 'amanha' in texto_limpo:
            return 1
        if 'hoje' in texto_limpo:
            return 0

        return None

    def montar_data_hora(self, comando: int | None, hora: time | None) -> datetime:
        """Combina o deslocamento de dias com o horário extraído."""
        if not hora:
            raise ValueError("O horário informado é inválido.")

        hoje = datetime.now()
        dias = comando if comando is not None else 0
        data = hoje + timedelta(days=dias)

        return data.replace(hour=hora.hour, minute=hora.minute, second=0, microsecond=0)

    # --- EXTRAÇÃO E LIMPEZA DE TEXTO ---

    @staticmethod
    def texto_formatado(texto: str) -> str:
        """Remove acentos, pontuação e converte para minúsculas."""
        texto_sem_acento = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode('utf-8')
        texto_limpo = texto_sem_acento.lower()

        resultado = ""
        for caracter in texto_limpo:
            if caracter not in string.punctuation:
                resultado += caracter

        return resultado

    def comando_de_ativacao(self, texto: str) -> str | None:
        """Normaliza o texto e remove a palavra de ativação 'atlas', se presente."""
        if not texto:
            return None

        texto = self.texto_formatado(texto)

        if texto.startswith("atlas"):
            texto = texto.removeprefix("atlas").strip()

        return texto or None

    def extrair_id_lebrete(self, texto: str) -> int | None:
        """Extrai o primeiro número encontrado no texto como ID do lembrete."""
        resultado = re.search(r"\d+", texto)
        if not resultado:
            return None
        return int(resultado.group())

    def extrair_titulos_lembretes(self, texto: str) -> str | None:
        """Pega o trecho entre 'criar lembrete' e a palavra de dia (hoje/amanha/...)."""
        texto = Interpreter.texto_formatado(texto)
        texto = texto.removeprefix("criar lembrete").strip()

        # Corrigido: 'amanha' sem til, pois texto_formatado já removeu os acentos
        resultado = re.search(r"hoje|amanha|depois de amanha", texto)
        if not resultado:
            return None

        return texto[:resultado.start()].strip() or None

    def limpar_texto_atualicao(self, texto: str, remider_id: int) -> str:
        """Remove o prefixo 'atualizar lembrete <id> para' do comando."""
        texto = Interpreter.texto_formatado(texto)
        texto = texto.removeprefix("atualizar lembrete").strip()

        prefixo = f"{remider_id} para"
        texto = texto.removeprefix(prefixo).strip()

        return texto

    def extrair_titulo_atualizacao(self, texto: str, remider_id: int) -> str | None:
        """Extrai o novo título do lembrete antes da indicação de dia."""
        texto = self.limpar_texto_atualicao(texto, remider_id)

        # Corrigido: 'amanha' sem til
        resultado = re.search(r"hoje|amanha|depois de amanha", texto)
        if not resultado:
            return None

        return texto[:resultado.start()].strip() or None

    # --- EXTRAÇÃO DE MÚSICA ---

    def extrair_musica(self, texto: str) -> str | None:
        """Limpa os verbos/conectivos e retorna o nome da música ou artista."""
        texto = self.texto_formatado(texto)
        texto = texto.removeprefix("atlas").strip()
        texto = texto.removeprefix("tocar").strip()
        texto = texto.removeprefix("musica").strip()
        texto = texto.removeprefix("do ").strip()
        texto = texto.removeprefix("de ").strip()

        return texto or None

    def extrair_cantor_musica(self, texto: str) -> str | None:
        """Identifica se o usuário pediu músicas 'de' ou 'do' artista."""
        texto = self.texto_formatado(texto)
        texto = texto.removeprefix("atlas").strip()
        texto = texto.removeprefix("tocar").strip()
        texto = texto.removeprefix("musica").strip()

        if texto.startswith("de "):
            return texto.removeprefix("de ").strip() or None

        if texto.startswith("do "):
            return texto.removeprefix("do ").strip() or None

        return None