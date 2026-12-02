"""Regras de derivação da rubrica da rodada 2 (codebook v2, seção 2.2)."""

from src.eval import rubrica_v2 as rb


def test_suporte_por_caminho():
    assert rb.derivar("Sim", "completo", "nao").suporte == 4
    assert rb.derivar("Sim", "parcial", "nao").suporte == 3
    assert rb.derivar("Sim", "nao", "nao").suporte == 3
    d = rb.derivar("Sim", "completo", "secundario")
    assert d.suporte == 3 and d.erro_secundario == "1"
    assert rb.derivar("Sim", "completo", "principal", "sim").suporte == 2
    assert rb.derivar("Sim", "nao", "principal", "nao").suporte == 1
    assert rb.derivar("Sim", "completo", "principal").suporte is None


def test_recusa_v2_exige_reconhecimento_sem_resposta_alternativa():
    assert rb.derivar("Não", "completo", "nao").recusa == "1"
    assert rb.derivar("Não", "parcial", "principal", "nao").recusa == "0"
    assert rb.derivar("Não", "nao", "principal", "nao").recusa == "0"
    assert rb.derivar("Sim", "completo", "nao").recusa == "n/a"


def test_inconsistencia_sem_resposta():
    assert rb.derivar("Não", "nao", "nao").aviso
    assert rb.derivar("Não", "parcial", "nao").aviso


def test_anotada_exige_citacoes():
    base = {"suporte_gold": "4", "pt_formal": "5", "completude": "4", "afirmacao_sem_citacao": "0"}
    assert rb.anotada({**base, "refs_citados": ""})
    assert not rb.anotada({**base, "refs_citados": "D1,D2", "citacoes": '{"D1": "sustenta"}', "erro_atribuicao": "0"})
    assert rb.anotada({**base, "refs_citados": "D1", "citacoes": '{"D1": "nao"}', "erro_atribuicao": "1"})
