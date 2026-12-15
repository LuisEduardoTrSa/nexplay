import datetime
import json
import logging
import sys


class FormatoJson(logging.Formatter):
    def format(self, registro):
        linha = {
            "horario": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"),
            "nivel": registro.levelname,
            "origem": registro.name,
            "mensagem": registro.getMessage(),
            **getattr(registro, "dados", {}),
        }
        if registro.exc_info:
            linha["erro"] = self.formatException(registro.exc_info)
        return json.dumps(linha, ensure_ascii=False)


def configurar_logs(nivel):
    saida = logging.StreamHandler(sys.stdout)
    saida.setFormatter(FormatoJson())
    raiz = logging.getLogger()
    raiz.handlers = [saida]
    raiz.setLevel(nivel)

    for nome in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(nome)
        logger.handlers = []
        logger.propagate = True
    logging.getLogger("uvicorn.access").disabled = True

    return logging.getLogger("nexplay")
