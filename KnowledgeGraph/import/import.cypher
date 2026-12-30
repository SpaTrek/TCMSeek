// ============================================================================
// TCMSeek 总知识图谱（totalgraph = db2graph 非质谱子图 + text2graph 文本画像）Neo4j 5 导入脚本
//
// 数据范围：仅非质谱部分。
//   不包含 MS_Data / MS2_Fragment 节点，也不包含 HAS_MS_DATA / HAS_MS2 边；
//   因此不含相对含量 percentage(%)、峰面积 NormArea、母离子 m/z、RT、质谱来源等质谱/含量数据。
//
// 导入方法（Neo4j 5，无需 APOC）：
//   docker cp nodes.csv        <neo4j-container>:/var/lib/neo4j/import/
//   docker cp rels_by_type     <neo4j-container>:/var/lib/neo4j/import/
//   docker cp import.cypher    <neo4j-container>:/var/lib/neo4j/import/
//   docker exec -it <neo4j-container> cypher-shell -u neo4j -p <password> -f /var/lib/neo4j/import/import.cypher
//
// 约定：
//   - 每个节点统一挂 :Node 标签 + 业务标签；n.id 为字符串主键（标签:业务键）
//   - 多标签节点（CHP|Herb、CPM|Formula）在 nodes.csv 的 label 列以 "|" 分隔；
//     导入时拆成 n.labels 列表（如 ['CHP','Herb']）并逐个挂上业务标签
//   - 原始属性 JSON 存于 n.props_json / r.props_json（字段见 README.md / schema.md）
//   - 文本补充属性在 n.props_json 内的 t2g_source / t2g_id / t2g_ids / t2g_props 键中
//   - 边按类型拆分在 rels_by_type/<TYPE>.csv（22 类），MERGE 关键字含 props_json 以保留同点对多条边
// ============================================================================

// ---- 0. 约束 ----
CREATE CONSTRAINT node_id IF NOT EXISTS FOR (n:Node) REQUIRE n.id IS UNIQUE;

// ---- 1. 节点（一次读入 nodes.csv；label 可含 "|" 表示多标签）----
LOAD CSV WITH HEADERS FROM 'file:///nodes.csv' AS row
MERGE (n:Node {id: row.id})
SET n.name = row.name,
    n.kind = split(row.label, '|')[0],
    n.labels = split(row.label, '|'),
    n.props_json = row.props;

// 主图业务标签（8 类）
MATCH (n:Node) WHERE 'CHP'                IN n.labels SET n:CHP;
MATCH (n:Node) WHERE 'CPM'                IN n.labels SET n:CPM;
MATCH (n:Node) WHERE 'TCM_Term'           IN n.labels SET n:TCM_Term;
MATCH (n:Node) WHERE 'Natural_Product'    IN n.labels SET n:Natural_Product;
MATCH (n:Node) WHERE 'Chemical_Compound'  IN n.labels SET n:Chemical_Compound;
MATCH (n:Node) WHERE 'Target'             IN n.labels SET n:Target;
MATCH (n:Node) WHERE 'Disease'            IN n.labels SET n:Disease;
MATCH (n:Node) WHERE 'Medicinal_Property' IN n.labels SET n:Medicinal_Property;

// text2graph 文本画像标签（9 类；其中 Herb 多数挂在 CHP 上、Formula 多数挂在 CPM 上）
MATCH (n:Node) WHERE 'Herb'       IN n.labels SET n:Herb;
MATCH (n:Node) WHERE 'Formula'    IN n.labels SET n:Formula;
MATCH (n:Node) WHERE 'Effect'     IN n.labels SET n:Effect;
MATCH (n:Node) WHERE 'Indication' IN n.labels SET n:Indication;
MATCH (n:Node) WHERE 'Nature'     IN n.labels SET n:Nature;
MATCH (n:Node) WHERE 'Meridian'   IN n.labels SET n:Meridian;
MATCH (n:Node) WHERE 'Toxicity'   IN n.labels SET n:Toxicity;
MATCH (n:Node) WHERE 'Source'     IN n.labels SET n:Source;
MATCH (n:Node) WHERE 'Extract'    IN n.labels SET n:Extract;

CREATE INDEX node_name    IF NOT EXISTS FOR (n:Node)    ON (n.name);
CREATE INDEX herb_name    IF NOT EXISTS FOR (n:Herb)    ON (n.name);
CREATE INDEX formula_name IF NOT EXISTS FOR (n:Formula) ON (n.name);
CREATE INDEX source_name  IF NOT EXISTS FOR (n:Source)  ON (n.name);

// ---- 2. 边（按类型分别导入；MERGE 带 props_json 保留同点对多条边）----

// ==== 2.A 主图关系（11 类，来自 db2graph）====

// 2.1 药材 → 化合物
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_COMPOUND.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_COMPOUND {props_json: row.props}]->(b);

// 2.2 药材 → 天然产物
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/CONTAINS.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:CONTAINS {props_json: row.props}]->(b);

// 2.3 天然产物 → 化合物
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/PRODUCES.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:PRODUCES {props_json: row.props}]->(b);

// 2.4 化合物 → 靶点（实验/数据库来源）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/TARGETS.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:TARGETS {props_json: row.props}]->(b);

// 2.5 化合物 → 靶点（预测结合）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/PREDICTED_TARGETS.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:PREDICTED_TARGETS {props_json: row.props}]->(b);

// 2.6 中成药 → 药材
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/COMPOSED_OF.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:COMPOSED_OF {props_json: row.props}]->(b);

// 2.7 中成药 → 疾病
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/INDICATES.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:INDICATES {props_json: row.props}]->(b);

// 2.8 中成药 → 中医术语（治则）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/TREATS_PRINCIPLE.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:TREATS_PRINCIPLE {props_json: row.props}]->(b);

// 2.9 疾病 → 靶点
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/ASSOCIATED_WITH.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:ASSOCIATED_WITH {props_json: row.props}]->(b);

// 2.10 药材 → 药性属性
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_PROPERTY.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_PROPERTY {props_json: row.props}]->(b);

// 2.11 药材 → 药材（同物异名/同义词）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/SYNONYM_OF.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:SYNONYM_OF {props_json: row.props}]->(b);

// ==== 2.B 文本画像关系（11 类，来自 text2graph）====

// 2.12 方剂/中成药 → 药材（原 text2graph CONTAINS 改名，避免与 2.2 冲突）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_INGREDIENT.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_INGREDIENT {props_json: row.props}]->(b);

// 2.13 药材 → 性味
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_NATURE.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_NATURE {props_json: row.props}]->(b);

// 2.14 药材 → 归经
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/ENTERS.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:ENTERS {props_json: row.props}]->(b);

// 2.15 药材/方剂 → 功效
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_EFFECT.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_EFFECT {props_json: row.props}]->(b);

// 2.16 药材/方剂 → 主治
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/TREATS.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:TREATS {props_json: row.props}]->(b);

// 2.17 药材 → 毒性
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_TOXICITY.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_TOXICITY {props_json: row.props}]->(b);

// 2.18 药材/方剂 → 出处（古籍/教材/药典/online）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/FROM_SOURCE.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:FROM_SOURCE {props_json: row.props}]->(b);

// 2.19 药材/方剂 → 古籍记载
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_RECORD.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_RECORD {props_json: row.props}]->(b);

// 2.20 药材 → 药典记载
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/HAS_PHARMACOPOEIA.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:HAS_PHARMACOPOEIA {props_json: row.props}]->(b);

// 2.21 药材 → 药材（配伍共现）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/COMBINES_WITH.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:COMBINES_WITH {props_json: row.props}]->(b);

// 2.22 药材 → 药材（附属）
LOAD CSV WITH HEADERS FROM 'file:///rels_by_type/ATTACHED_TO.csv' AS row
MATCH (a:Node {id: row.start_id}), (b:Node {id: row.end_id})
MERGE (a)-[r:ATTACHED_TO {props_json: row.props}]->(b);

// ---- 3. 导入后自检 ----
// 期望：节点 280,975；标签（多标签重复计）CHP 9,014、CPM 8,977、Herb 11,794、Formula 34,653、
//       Chemical_Compound 147,822、Target 19,700、Disease 18,418、TCM_Term 1,810、
//       Natural_Product 4,810、Medicinal_Property 23,517、Effect 2,008、Indication 6,291、
//       Source 178、Extract 87、Nature 25、Meridian 14、Toxicity 5
//       关系 10,852,698（22 类，见 README.md）
MATCH (n) RETURN labels(n) AS labels, count(*) AS c ORDER BY c DESC;
MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS c ORDER BY c DESC;

// 常用查询示例：
// 1) 黄芪（CHP 节点已挂 :Herb）的完整画像：主图边 + 文本边
// MATCH (h:Node {id:'CHP:CHP01717'})-[r]->(x) RETURN type(r), x.name, r.props_json LIMIT 80;
// 2) 黄芪的性味/归经/功效/毒性
// MATCH (h:CHP {name:'黄芪'})-[r]-(x) WHERE type(r) IN ['HAS_NATURE','ENTERS','HAS_EFFECT','HAS_TOXICITY','HAS_RECORD','HAS_PHARMACOPOEIA','FROM_SOURCE']
// RETURN type(r), x.name, r.props_json LIMIT 50;
// 3) 四逆散（CPM 正名版本）的方剂组成
// MATCH (f:CPM {name:'四逆散'})-[r:HAS_INGREDIENT]->(h) RETURN h.name, r.props_json;
// 4) 所有四逆散（含古籍异本，独立 Formula 节点）
// MATCH (f:Formula {name:'四逆散'})-[r:HAS_INGREDIENT]->(h) RETURN f.id, h.name, r.props_json;
// 5) 只查 text2graph 新增药材
// MATCH (h:Herb) WHERE NOT h:CHP RETURN count(h);
