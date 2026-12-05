-- Isolated smoke tests; ROLLBACK leaves no fixture data.
BEGIN;
INSERT INTO species VALUES (9606, 'Homo sapiens');
INSERT INTO gene(namespace,external_id,species_id,symbol) VALUES ('NCBI Gene','440672',9606,'NUDT4B'),('NCBI Gene','123',9606,'TEST');
INSERT INTO gene_alias SELECT id,'SHARED' FROM gene;
INSERT INTO protein VALUES ('A0A024RBG1',9606,'Example protein');
INSERT INTO source(name,url) VALUES ('fixture','https://example.org');
INSERT INTO import_batch(source_id,retrieved_at,sha256,status) VALUES (1,now(),repeat('a',64),'completed');
INSERT INTO go_term VALUES ('GO:0005515');
INSERT INTO go_term_version VALUES ('GO:0005515','fixture-v1','protein binding','molecular_function');
INSERT INTO annotation(protein_accession,go_id,ontology_version,batch_id,external_id,qualifier,is_not,evidence_code,reference,assigned_by)
VALUES ('A0A024RBG1','GO:0005515','fixture-v1',1,'fixture-1','enables',false,'IPI','PMID:1','fixture'),
('A0A024RBG1','GO:0005515','fixture-v1',1,'fixture-2','enables',false,'IDA','PMID:2','fixture'),
('A0A024RBG1','GO:0005515','fixture-v1',1,'fixture-3','NOT|enables',true,'IEA','GO_REF:1','fixture');
INSERT INTO app_user(username,password_hash,role) VALUES ('tester','fixture-hash','maintainer');
INSERT INTO gene_set(owner_id,name) VALUES (1,'test set');
INSERT INTO gene_set_member(set_id,gene_id) SELECT 1,id FROM gene WHERE external_id='440672';
DO $$
BEGIN
  IF (SELECT count(*) FROM gene_alias WHERE alias='SHARED') <> 2 THEN RAISE EXCEPTION 'Ambiguous alias lost'; END IF;
  IF (SELECT count(*) FROM annotation WHERE NOT is_not) <> 2 OR (SELECT count(DISTINCT protein_accession) FROM annotation WHERE NOT is_not) <> 1 THEN RAISE EXCEPTION 'Evidence counts incorrect'; END IF;
  BEGIN INSERT INTO gene_set_member(set_id,gene_id) SELECT 1,id FROM gene WHERE external_id='440672'; RAISE EXCEPTION 'duplicate accepted'; EXCEPTION WHEN unique_violation THEN NULL; END;
  BEGIN INSERT INTO gene_set_member(set_id,gene_id) VALUES (1,999999); RAISE EXCEPTION 'missing gene accepted'; EXCEPTION WHEN foreign_key_violation THEN NULL; END;
  BEGIN INSERT INTO go_term VALUES ('INVALID'); RAISE EXCEPTION 'invalid GO accepted'; EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN INSERT INTO annotation(protein_accession,go_id,ontology_version,batch_id,external_id,qualifier,is_not,evidence_code,reference,assigned_by) VALUES ('A0A024RBG1','GO:0005515','fixture-v1',1,'fixture-1','enables',false,'IPI','PMID:1','fixture'); RAISE EXCEPTION 'duplicate evidence accepted'; EXCEPTION WHEN unique_violation THEN NULL; END;
END $$;
ROLLBACK;
