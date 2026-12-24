select count(*) from jobs where salary is not null and trim(salary)!=''  
union all
select count(*) from jobs;

select count(*) from jobs WHERE ai_enriched=False
union all
select count(*) from jobs;

select count(*) from jobs;

select * from jobs WHERE
 -- not ai_enriched and not ignored AND
  id in (601249)

select title, company, location, url, markdown , salary, required_technologies, optional_technologies from jobs
-- update jobs set ai_enriched=1, flagged=1, comments='AI enrichment hangs on this job'

select created, comments,salary, modality, hybrid_info, required_technologies, optional_technologies from jobs where flagged=1 order by created DESC;
update jobs set ai_enriched=0, salary=NULL, required_technologies=NULL, optional_technologies=NULL, modality=null, hybrid_info=null, ignored=null
-- WHERE modality is null
where flagged=1 and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 1 DAY);
--LIMIT 5;

 AND DATE(created) >= '2026-03-18 15:50:00'
 -- AND DATE(created) >= DATE_SUB(CURDATE(), INTERVAL 8 HOUR)

/* and id=506471 */
/* where id=XXXXXXXX */

select title, markdown from jobs where web_page='Linkedin' and len(markdown)< 30 and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 8 HOUR) and not (ignored or applied or closed or discarded or seen) ; 

UPDATE jobs j
JOIN jobs d ON j.duplicated_id = d.id
SET j.duplicated_id = NULL
WHERE trim(lower(j.title)) != trim(lower(d.title)) OR trim(lower(j.company)) != trim(lower(d.company));

select url, markdown from jobs WHERE trim(REGEXP_REPLACE(CONVERT(markdown USING utf8mb3),'\n','')) = '';
delete from jobs where trim(REGEXP_REPLACE(CONVERT(markdown USING utf8mb3),'\n','')) = '';

select title, company, markdown, url from jobs where jobs.web_page rlike 'linkedin' and jobs.title rlike 'forward';

select * from jobs where jobs.web_page='Indeed' order by created DESC;

delete 
from jobs where jobs.web_page='Infojobs' and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 8 HOUR) and not (ignored or applied or closed or discarded or seen) ;

update jobs set web_page='Linkedin' where url like '%linkedin%';


select id, ai_enriched, title, ai_enrich_error, modified from jobs where ai_enrich_error is null and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 7 DAY) and not (discarded or ignored) order by modified desc limit 10;

update jobs set ai_enriched=False, cv_match_percentage=null, salary=null, required_technologies=null, optional_technologies=null, modality=null
where ai_enrich_error is not null and DATE(modified) > DATE_SUB(CURDATE(), INTERVAL 1 day) and not (discarded or ignored or applied);

update jobs set ai_enriched=False, cv_match_percentage=null, salary=null, required_technologies=null, optional_technologies=null, modality=null
where ai_enriched and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 5 hour) and not (discarded or ignored or applied) order by created limit 3;

select id, cv_match_percentage, title, ai_enriched, ai_enrich_error, modified from jobs where cv_match_percentage = -1 and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 7 DAY);

SELECT url FROM jobs WHERE web_page='Indeed';
update jobs set ai_enriched=0, ai_enrich_error=null WHERE ai_enrich_error is not null and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 1 DAY) ;

-- Re-enrich the rows written while the repeat_penalty=1.3 regression was live (since 2026-09-18).
-- ai_enriched=NULL puts them back in the pending queue and the aiEnrich worker repopulates every field.
-- Only ai_enriched/ai_enrich_error are reset: update_enrichment() writes with COALESCE, so a freshly
-- extracted non-null value overwrites the thin one and nothing is lost when the new run finds none.
update jobs set ai_enriched=null, ai_enrich_error=null
where ai_enriched=1 and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 1 DAY) and not (ignored or discarded or closed) limit 20;

select id, company from jobs where applied order by created desc

select title, created, ai_enriched, ai_enrich_error, salary, required_technologies, optional_technologies
from jobs
/*update jobs set ai_enriched =0, ai_enrich_error=NULL, salary=NULL, required_technologies =null, optional_technologies =null*/
where DATE(created) > DATE_SUB(CURDATE(), INTERVAL 1 HOUR) and ai_enriched and salary is not null order by created desc;

select * from jobs where not (required_technologies like '%Java%' or required_technologies like '%Python%' or required_technologies like '%Scala%' or required_technologies like '%Clojure%');

select title, markdown from jobs where salary is null and required_technologies is null and optional_technologies is null


DELETE 
-- SELECT title, markdown, created 
from jobs where not ignored and not applied and DATE(created) > DATE_SUB(CURDATE(), INTERVAL 7 DAY) and comments is NULL AND web_page = 'Infojobs';

select count(*) from jobs

select * from jobs where not ignored and not applied and DATE(created) < DATE_SUB(CURDATE(), INTERVAL 1 DAY) and comments is null

select id,title,company,created, applied, flagged, seen
from jobs
where (DATE(created) < DATE_SUB(CURDATE(), INTERVAL 20 DAY) and not applied and not flagged and not seen) or
      (DATE(created) < DATE_SUB(CURDATE(), INTERVAL 30 DAY) and not applied and not flagged)
order by created desc

select id, created, title, applied, ignored
from jobs where DATE(created) < DATE_SUB(CURDATE(), INTERVAL 10 DAY) and applied is null or applied=False;
select * from jobs where DATE(created) < DATE_SUB(CURDATE(), INTERVAL 40 DAY) and not applied and not ignored;


select * from jobs where required_technologies rlike '(java|python|scala|clojure)';

select id, title, company, markdown, created from jobs 
update jobs set ignored=true  
where title rlike '(SAP|ABAP|HANA|COBOL|DevOps)' and not (ignored or applied or closed)
order by created desc;

select * from jobs where title like 'Senior Full Stack Developer (Java/Angular) - 100% Remoto'

select * from jobs where url like '%glassdoor%'

select * from jobs where  DATE(created) < DATE_SUB(CURDATE(), INTERVAL 7 DAY) and not (seen or `like` or ignored or applied or discarded or closed or  
interview_rh or interview or interview_tech or interview_technical_test or interview_technical_test_done)

select r.counter, r.ids, r.title, r.company
from (select count(*) as counter, GROUP_CONCAT(CAST(id as CHAR(50)) SEPARATOR ',') as ids, title, company 
		from jobs 
		where DATE(created) < DATE_SUB(CURDATE(), INTERVAL 7 DAY) and not (seen or `like` or ignored or applied or discarded or closed or
				interview_rh or interview or interview_tech or interview_technical_test or interview_technical_test_done)
		group by title, company
	) as r
where r.counter>1
order by r.counter desc

delete from jobs where id in (445342)

select title, company, markdown from jobs where id in (508990)

select * from jobs where id = 69103

select id, title, company from jobs where jobId = 4081331701
select id, title, company, markdown from jobs where id = 32998;

update jobs set salary=NULL where 
salary LIKE '%Salary range not specified%' or
salary like '%Salario a convenir%' or 
salary like '%Not specified%' or 
salary like '%No salary information%'

update jobs set
applied = 1,
comments ='Applied in https://job-boards.greenhouse.io/outlier/jobs/4490427005?gh_src=e2e12c345us'
where id = 4147


select r.counter, r.ids, r.title, r.company, r.max_created, created_ids
from (select count(*) as counter,
            GROUP_CONCAT(CAST(id as CHAR(50)) SEPARATOR ',') as ids,
            max(created) as max_created,
            GROUP_CONCAT(CAST(created as CHAR(50)) SEPARATOR ',') as created_ids,
            title, company
        from jobs
        where not (seen or `like` or ignored or applied or discarded or
                    closed or interview_rh or interview or interview_tech or
                    interview_technical_test or interview_technical_test_done)
        group by title, company
    ) as r
where r.counter>1
order by r.counter desc, r.title, r.company, r.max_created desc

select id, title, company, applied, modified, ignored from jobs where ignored order by modified desc limit 100;
select id, title, company, applied, created, merged, modified, ignored from jobs where merged is not null order by merged desc;
update jobs set merged=null where created=merged;

select id, title from jobs where date(modified)=CURDATE()  order by modified desc
update jobs set ignored=null where id=261283;

select * from  jobs where id IN (437619)


SELECT id, salary, title, company
FROM jobs
WHERE (lower(required_technologies) rlike 'java([^script]|$)|spring|python|scala([^bility]|$)|clojure' or lower(title) rlike 'java([^script]|$)|spring|python|scala([^bility]|$)|clojure' or lower(CONVERT(markdown USING utf8mb4) COLLATE utf8mb4_0900_ai_ci) rlike 'java([^script]|$)|spring|python|scala([^bility]|$)|clojure')
 and DATE(created) >=     DATE_SUB(CURDATE(),  INTERVAL 1 DAY)
 and (ai_enriched)
 and not (seen or ignored or applied or discarded or closed)
ORDER BY salary desc,  created  desc



update jobs set salary=null where salary = 'Salario no disponible' or salary = 'Paquete retributivo muy competitivo acorde a la valía del candidato'
or salary = 'Salario a convenir';

/* View total # applied job offers and total # of them closed or discarded*/
select
	(select count(jobId) from jobs where applied and not discarded and not closed) as 'applied and not discarded or closed',
	(select count(jobId) from jobs where applied and (discarded or closed)) as 'applied discarded or closed';
/* View applied job offers by company, followed by applied and closed or discarded ones */
select j1.id, j1.title, j1.company as applied, j2.company as c2, isnull(j2.company) as closedOrDiscarded
from jobs j1 
left join jobs j2 on j2.id=j1.id and not j2.closed and not j2.discarded
where j1.applied
order by closedOrDiscarded, j1.company;


select distinct(company) from jobs where applied and not discarded and not closed;

select id, title, company, markdown from jobs where company like '%Aaron%' and title like 'Java spark%' and applied;


update jobs set ignored = true where (ignored is null or ignored = FALSE) and (company = 'Refonte Learning' or company = 'Refonte Technologies');

-- update jobs set comments=null, scrapper_enriched=0
-- where scrapper_enriched and comments like '%Salary scrapped from Glassdoor: https://www.glassdoor.com/Salary/Braintrust%'
-- or salary like '%From glassdoor: Sr. Software Engineer - $136K-$185K%';

update jobs set salary=null, scrapper_enriched=0
where salary = 'From glassdoor: Sr. Software Engineer - $136K-$185K';

select comments from jobs 
where comments like '%From glassdoor: Sr. Software Engineer - $136K-$185K%';

UPDATE jobs SET company='Aditelsa'
WHERE id=31097

select id,  title, salary, required_technologies, optional_technologies, 
company, client, comments, flagged, `like`, ignored, seen, applied, discarded, closed, 
interview_rh, interview, interview_tech, interview_technical_test, interview_technical_test_done, 
ai_enriched, easy_apply
    from jobs where id in (30755, 31097)
    order by created asc

select * from jobs where merged_id is not null order by merged desc;

SELECT config_id, job_created
FROM config_view_1 where job_created > DATE_SUB(NOW(), INTERVAL 50 MINUTE) LIMIT 100

SELECT config_id, job_created
FROM config_view_1 WHERE job_created > DATE_SUB(NOW(), INTERVAL 1 DAY) LIMIT 100

select * from filter_configurations order by ordering ASC;
    
-- Statistics
SELECT CONVERT(created,DATE) as createdDate, CONVERT(created,TIME) as createdTime from jobs order by created;
select s.createdDate, s.createdTime
from (SELECT CONVERT(created,DATE) as createdDate, CONVERT(created,TIME) as createdTime from jobs order by created) as s
group by createdDate;
 
 SELECT CONVERT(created,TIME) as timeCreated, count(*) as total
from jobs
group by timeCreated
order by timeCreated

SELECT HOUR(created) AS hour, max(web_page), COUNT(*) AS total
FROM jobs GROUP BY HOUR(created), web_page
order by web_page, hour


select concat('Applied: ',count(id)) as count from jobs where applied union all
select concat('Call or interview (rh): ',count(id)) as count from jobs where interview or interview_rh union all
select concat('Interview or tech/test: ',count(id)) as count from jobs where interview_tech or interview_technical_test union all
select concat('Discarded: ',count(id)) as count from jobs where discarded;

SELECT id, title, company, applied, ignored, discarded, closed, created, modified, ai_enrich_error
FROM jobs
where modified >= DATE_SUB(NOW(), INTERVAL 30 MINUTE) and modified <> created
order by modified desc  

SELECT id, title, markdown, company
FROM jobs
WHERE id=355109 and cv_match_percentage is null and not (ignored or discarded or closed)
ORDER BY created desc
LIMIT 2

update jobs set cv_match_percentage = 1 where cv_match_percentage=-1;

select id, markdown from jobs order by created desc;

insert into jobs (jobId,title,markdown,`location`,url) values (
    'handMade0000001',
    'DELETE ME',
    'todo','handMade', 'https://www.linkedin.com/posts/luismarquezperez_encontrar-trabajo-lhh-share-7396576958068891648-uwle?utm_source=share&utm_medium=member_desktop&rcm=ACoAAAZZizwBuntXrHiItXZY-quYzSMB_DQy5oM')

select * from jobs where jobId like '%handMade%' and not applied;
delete from jobs where jobId  = 'handMade0000001';

select * from jobs where jobId like '%handMade%';


--- JOBS SNAPSHOTS

select * from job_snapshots where company rlike 'tobeit' and title RLIKE 'Senior Backend Engineer'

select * from job_snapshots
inner join jobs on jobs.`jobId` = job_snapshots.job_id and jobs.web_page=job_snapshots.web_page
order by snapshot_at desc



--- SKILL MANAGER

select * from job_skills where coalesce(enrich_requested, 0) = 0  and verified = 1 order by ai_enriched desc, created desc limit 100;
select count(*) from job_skills where coalesce(verified, 0) = 0;
select * from job_skills where coalesce(verified, 0) = 0;
select * from job_skills where verified = 0;
select * from job_skills where name in ('Talend Big Data');
/*   'LLM', 'LLMs', 'Large Language Models', 'RAG', 'RAG applications', 'RAG systems', 'Sistemas RAG', 'Retrieval Augmented Generation', 'Retrieval-Augmented Generation', 'agents', 'AI agents', 'agentes', 'LLM Agents', 'Agentic AI frameworks', 'Agentic Frameworks', 'agent orchestration', 'Agentic Orchestration', 'agentic AI development', 'Agentic AI bot development', 'MCP', 'Mcp', 'Model Context Protocol', 'Prompt Engineering', 'Prompt engineering...', 'prompting', 'prompts', 'Claude', 'Anthropic Claude', 'Claude Agent SDK', 'Claude Agents SDK', 'Semantic Search', 'búsqueda semántica', 'Quantization', 'quantisation', 'cuantización', 'Model quantization', 'Vector Databases', 'bases de datos vectoriales', 'vector stores', 'Megatron', 'Megatron-LM', 'Megatron Bridge', 'Megatron-Bridge', 'NVIDIA NeMo', 'NeMo', 'NVIDIA NeMo/Megatron', 'Tool Calling', 'function calling', 'tool/function calling', 'Tool Use / Function Calling', 'Model Registries', 'Model Registry', 'Gemini', 'Google Gemini', 'Vertex', 'Vertex Ai', 'vertexAI', 'Google Vertex AI', 'Google Cloud Vertex AI', 'computer vision', 'vision artificial', 'Visión por computador', 'Hugging Face', 'Hugging Face ecosystem', 'LangGraph', 'LangGraph/LangChain', 'Scikit Learn', 'Scikit-learn', 'sklearn', 'Knowledge distillation', 'distillation', 'OWASP Top 10 for LLMs', 'OWASP Top 10', 'MITRE ATLAS', 'MITRE ATLAS framework', 'AWS', 'Amazon Web Services', 'AWS services', 'Azure', 'Microsoft Azure', 'Google Cloud', 'Google Cloud Platform', 'Gcp', 'Amazon Athena', 'AWS Athena', 'Athena', 'Amazon Redshift', 'AWS Redshift', 'Redshift', 'Amazon SageMaker', 'AWS SageMaker', 'SageMaker', 'Amazon Kinesis', 'Kinesis', 'Amazon Neptune', 'Neptune', 'AWS Lambda', 'Lambda', 'AWS S3', 'S3', 'AWS Fargate', 'Fargate', 'AWS Glue', 'Glue', 'AWS SQS', 'Sqs', 'AWS Step Functions', 'Step Functions', 'AWS Bedrock', 'Bedrock', 'AWS KMS', 'KMS', 'AWS Secrets Manager', 'Secrets Manager', 'Secret Manager', 'AWS Iot Core', 'IoT Core', 'AWS EC2', 'Ec2', 'Aks', 'EKS/AKS', 'Eks', 'ECS/EKS', 'Key Vault', 'Azure Key Vault', 'Azure Synapse', 'Azure Synapse Analytics', 'Synapse', 'Azure OpenAI', 'Azure OpenAI Service', 'Azure AD', 'Entra ID', 'Microsoft Entra ID', 'Azure API Management', 'API Management', 'Cosmos DB', 'Azure Cosmos Db Gremlin', 'BigQuery', 'Google BigQuery', 'GKE', 'Google Kubernetes Engine', 'Pub/Sub', 'Google Cloud Pub/Sub', 'Terraform', 'Teraform', 'Infrastructure as Code', 'IaC', 'Infrastructure-as-Code', 'CI/CD', 'CI/CD pipelines', 'CI/CD practices', 'CI/CD automation', 'Argo CD', 'Argocd', 'GitOps', 'GitOps workflows', 'GitLab CI', 'GitLab CI/CD', 'Git Flow', 'GitFlow', 'Git', 'Git y GitHub', 'Git / GitHub', 'Docker Compose', 'docker Compose', 'Helm', 'Helm Charts', 'Open Policy Agent', 'OPA', 'OpenTelemetry', 'Open Telemetry', 'Elastic Stack', 'Elk', 'Kafka', 'Apache Kafka', 'Apache Kafka/Confluent', 'Airflow', 'Apache Airflow', 'Spark', 'Apache Spark', 'Apache Tomcat', 'Tomcat', 'Apache HTTP', 'Apache Httpd', 'WebLogic', 'Oracle WebLogic', 'WebSphere', 'websphere', 'IBM WebSphere', 'Microsoft Fabric', 'Fabric', 'Power BI', 'PowerBI', 'Power Platform', 'PowerPlatform', 'Microsoft Power Platform', 'Microsoft 365', 'Office365', 'REST', 'REST API', 'REST APIs', 'API REST', 'APIs REST', 'RestAPIs', 'RESTFul', 'APIs RESTful', 'API', 'APIs', 'Application Programming Interface', 'OpenAPI', 'OpenAPI 3', 'OpenAPI 3.0', 'OpenAPI 3.x', 'Open API', 'OpenAPI/Swagger', 'Openapi Swagger', 'OAuth', 'Oauth 2.0', 'Oauth2', 'Oauth2.0', 'OIDC', 'Openid Connect', 'OAuth2/OIDC', 'OAuth2/OpenID Connect', 'OIDC / OAuth2', 'Oauth2 Oidc', 'SAML', 'Saml 2', 'RBAC', 'role-based access control', 'RBAC/ABAC', 'Rest Assured', 'RestAssured', 'SOAP', 'Web Service', 'Web Services', 'Webservices', 'Domain-Driven Design', 'Domain-Driven Design (Ddd)', 'DDD', 'Hexagonal Architecture', 'Arquitectura Hexagonal', 'Clean Code', 'Clean Code Principles', 'SOLID', 'SOLID principles', 'Design Patterns', 'patrones de diseño', 'Microservices', 'Microservices Architecture', 'Microservicios', 'Event-driven architecture', 'event-driven architectures', 'Agile', 'Agile methodologies', 'Metodologías Agile', 'metodologías ágiles', 'Agiles', 'Agile/Scrum', 'Agile / Scrum / SAFe', 'SCRUM / AGILE', 'Agile/Scrum methodologies', 'metodologías Agile / Scrum', 'metodologías Agile/Scrum', 'Scrum', 'Scrum / Kanban', 'Scrum/Kanban', 'Professional Scrum Master / PSM Advanced', 'PSM', 'TDD', 'Test Driven Development', 'TDD/BDD', 'Spec Driven Development', 'Spec-Driven Development', 'Data Modeling', 'Data Modelling', 'ETL', 'ETL processes', 'ETL/ELT', 'ETL/ELT processes', 'ETL/ELT Architectures', 'Lakehouse', 'Data Lakehouse', 'Lakehouse architectures', 'Data Lakehouse Architectures', 'GDPR', 'RGPD', 'Observability', 'Observabilidad', 'Monitoring', 'Monitorización', 'Gatling', 'Galting', 'Liquibase', 'Liquidbase'  */
update job_skills set verified = 0 where name in ('Maven', 'Maven / Gradle', 'AI', 'Artificial Intelligence', 'IA', 'Inteligencia Artificial', 'Künstliche Intelligenz', 'Generative AI', 'GenAI', 'IA generativa', 'Inteligencia artificial generativa');
select name from job_skills;
SELECT GROUP_CONCAT(DISTINCT name ORDER BY name ASC SEPARATOR ',') AS names
FROM job_skills;
select * from job_skills where disabled!=0;
select * from job_skills where ai_enriched != 1;
SELECT *
FROM job_skills
WHERE name REGEXP '^[^[:space:]]+([[:space:]]+[^[:space:]]+){4,}$'
ORDER BY created DESC;
select * from job_skills where ai_enriched = 1 and category is null or category = '' limit 10;
select * from job_skills where job_skills.name like '%Fix protocol%';
select * from job_skills where job_skills.name rlike 'websphere';
select * from job_skills where disabled = 1;
UPDATE job_skills SET enrich_requested = 1 WHERE COALESCE(ai_enriched, 0) = 1;
select * from job_skills where enrich_requested = 1 and COALESCE(ai_enriched, 0) = 0;
select * from job_skills where length(name) < 2;
select no_learning_path, total_skills from (select count(*) as no_learning_path from job_skills WHERE learning_path IS NULL OR JSON_LENGTH(learning_path) = 0) as a
cross join (select count(*) as total_skills from job_skills) as b;
select count(*)  from job_skills WHERE learning_path IS NULL OR JSON_LENGTH(learning_path) = 0
union all select count(*) as total_skills from job_skills;
select distinct learning_path, GROUP_CONCAT(name,',') from job_skills GROUP BY learning_path,name;
update job_skills set learning_path = null;
update job_skills set ai_enriched = null, category = null, description = null, learning_path=null
where name = 'Fix protocol';
where name like '%idempotency%' limit 1;
where ai_enriched = 1 and (category is null or category = '') limit 10;
UPDATE job_skills
SET ai_enriched = 0
WHERE ai_enriched = 1
  AND (description IS NULL OR description = '')
  AND verified = 0
  AND enrich_requested = 0;
update job_skills set enrich_requested = 0 where enrich_requested = 1 and ai_enriched = 0;

delete from job_skills where job_skills.name = 'Control-M';

--- Filter Configurations

select * from filter_configurations;

--- Watcher Service (filter configurations)
select * from watcher_match;



-- Locks
show open tables where in_use>0;

show performance_schema.processlist;

SHOW ENGINE INNODB STATUS\G;

SHOW PROCESSLIST;

SHOW FULL PROCESSLIST;   -- This shows que query locking  the table

SHOW ENGINE INNODB STATUS\G; 