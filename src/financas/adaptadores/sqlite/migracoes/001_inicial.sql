CREATE TABLE compromissos (
    id TEXT PRIMARY KEY,
    descricao TEXT NOT NULL,
    credor TEXT NOT NULL,
    tipo TEXT NOT NULL,
    valor_parcela_centavos INTEGER NOT NULL,
    dia_vencimento INTEGER NOT NULL,
    parcelas_total INTEGER,
    parcelas_restantes INTEGER,
    saldo_quitacao_centavos INTEGER,
    saldo_quitacao_em TEXT,
    ativo INTEGER NOT NULL
);

CREATE TABLE ocorrencias (
    id TEXT PRIMARY KEY,
    compromisso_id TEXT NOT NULL REFERENCES compromissos(id),
    vencimento TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    estimado INTEGER NOT NULL,
    status TEXT NOT NULL,
    paga_em TEXT,
    lembrete_enviado_em TEXT,
    UNIQUE (compromisso_id, vencimento)
);
CREATE INDEX idx_ocorrencias_status ON ocorrencias(status, vencimento);

CREATE TABLE auditoria (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    momento TEXT NOT NULL,
    origem TEXT NOT NULL,
    entidade TEXT NOT NULL,
    entidade_id TEXT NOT NULL,
    antes_json TEXT,
    depois_json TEXT,
    descricao TEXT NOT NULL,
    lote_id TEXT,
    desfaz_id TEXT
);
CREATE INDEX idx_auditoria_lote ON auditoria(lote_id);
CREATE INDEX idx_auditoria_desfaz ON auditoria(desfaz_id);
CREATE INDEX idx_auditoria_momento ON auditoria(momento);
