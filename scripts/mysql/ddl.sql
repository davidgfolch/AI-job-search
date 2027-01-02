-- MySQL dump 10.13  Distrib 9.4.0, for Linux (x86_64)
--
-- Host: localhost    Database: jobs
-- ------------------------------------------------------
-- Server version	9.4.0

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `jobs`
--

-- DROP TABLE IF EXISTS `jobs`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE if not exists `jobs` (
  `id` int NOT NULL AUTO_INCREMENT,
  `jobId` varchar(100) NOT NULL,
  `title` varchar(300) NOT NULL,
  `company` varchar(200) DEFAULT NULL,
  `location` varchar(200) NOT NULL,
  `url` varchar(300) NOT NULL,
  `markdown` blob NOT NULL,
  `created` datetime DEFAULT CURRENT_TIMESTAMP,
  `salary` varchar(200) DEFAULT NULL,
  `ignored` tinyint(1) DEFAULT '0',
  `applied` tinyint(1) DEFAULT '0',
  `discarded` tinyint(1) DEFAULT '0',
  `interview_rh` tinyint(1) DEFAULT '0',
  `interview` tinyint(1) DEFAULT '0',
  `interview_tech` tinyint(1) DEFAULT '0',
  `interview_technical_test` tinyint(1) DEFAULT '0',
  `interview_technical_test_done` tinyint(1) DEFAULT '0',
  `comments` blob,
  `ai_enriched` tinyint(1) DEFAULT '0',
  `required_technologies` varchar(1000) DEFAULT NULL,
  `optional_technologies` varchar(1000) DEFAULT NULL,
  `easy_apply` tinyint(1) DEFAULT '0',
  `closed` tinyint(1) DEFAULT '0',
  `seen` tinyint(1) DEFAULT '0',
  `like` tinyint(1) DEFAULT '0',
  `modified` timestamp NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  `client` varchar(200) DEFAULT NULL,
  `flagged` tinyint(1) DEFAULT '0',
  `ai_enrich_error` varchar(500) DEFAULT NULL,
  `web_page` varchar(100) DEFAULT NULL,

  PRIMARY KEY (`id`),
  UNIQUE KEY `jobId` (`jobId`),
  KEY `title_index` (`title`),
  KEY `company_index` (`company`),
  KEY `client_index` (`client`),
  KEY `salary_index` (`salary`),
  KEY `ignored_index` (`ignored`),
  KEY `seen_index` (`seen`),
  KEY `applied_index` (`applied`),
  KEY `discarded_index` (`discarded`),
  KEY `closed_index` (`closed`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE jobs ADD COLUMN cv_match_percentage TINYINT NULL;
ALTER TABLE jobs ADD INDEX cv_match_percentage_index (cv_match_percentage);
ALTER TABLE jobs ADD INDEX created_index (created);
alter table jobs add column duplicated_id int DEFAULT NULL;
alter table jobs add CONSTRAINT FK_DUPLICATED_ID 
FOREIGN KEY (duplicated_id) REFERENCES jobs(id) ON DELETE SET NULL;

ALTER TABLE jobs ADD COLUMN modality ENUM('REMOTE', 'HYBRID', 'ON_SITE') DEFAULT NULL;


-- DROP TABLE IF EXISTS `job_skills`;
CREATE TABLE if not exists `job_skills` (
  `name` varchar(255) NOT NULL,
  `description` text,
  `learning_path` json DEFAULT NULL,
  `disabled` tinyint(1) DEFAULT '0',
  PRIMARY KEY (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE job_skills ADD COLUMN ai_enriched TINYINT(1) DEFAULT 0;
ALTER TABLE job_skills ADD COLUMN category VARCHAR(255);
ALTER TABLE job_skills ADD COLUMN created DATETIME DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE job_skills ADD COLUMN modified TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP;
ALTER TABLE job_skills ADD COLUMN verified TINYINT(1) DEFAULT 1;
ALTER TABLE job_skills ADD COLUMN enrich_requested TINYINT(1) DEFAULT 0;
ALTER TABLE job_skills ADD COLUMN enrich_error VARCHAR(500) DEFAULT NULL;
--
-- Migration: index the aiEnrichSkill idle-loop scans.
-- The worker polls pending enrichment, learning paths, categories and duplicate names
-- every cycle; these columns had no index, so each poll scanned the full table (and the
-- learning-path/category queries also sorted it).
--
ALTER TABLE job_skills ADD INDEX idx_job_skills_pending (ai_enriched, verified);
ALTER TABLE job_skills ADD INDEX idx_job_skills_requested_order (enrich_requested DESC, modified DESC, name);
ALTER TABLE job_skills ADD INDEX idx_job_skills_enriched_order (ai_enriched, disabled, name);
ALTER TABLE job_skills ADD INDEX idx_job_skills_verified (verified, name);



CREATE TABLE IF NOT EXISTS `filter_configurations` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(255) NOT NULL,
  `filters` JSON NOT NULL,
  `notify` TINYINT(1) DEFAULT 0,
  `created` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `modified` TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name_unique` (`name`),
  KEY `name_index` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE filter_configurations ADD COLUMN statistics TINYINT(1) DEFAULT 1;
ALTER TABLE filter_configurations ADD COLUMN pinned BOOLEAN DEFAULT True;
ALTER TABLE filter_configurations ADD COLUMN ordering INT DEFAULT 0;
ALTER TABLE filter_configurations CHANGE COLUMN notify watched TINYINT(1) DEFAULT 0;


-- Table structure for table `watcher_match`
CREATE TABLE IF NOT EXISTS `watcher_match` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `config_id` INT NOT NULL,
    `job_id` INT NOT NULL,
    `deleted` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_config_del_created` (`config_id`, `deleted`, `created_at`),
    KEY `idx_job_id` (`job_id`),
    KEY `idx_cleanup` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;


-- Table structure for table `job_snapshots`
CREATE TABLE if not exists `job_snapshots` (
  `id` int NOT NULL AUTO_INCREMENT,
  `job_id` varchar(100) NOT NULL,
  `platform` varchar(50) DEFAULT NULL,
  `original_created_at` datetime DEFAULT NULL,
  `snapshot_at` datetime NOT NULL,
  `snapshot_reason` enum('DELETED','APPLIED','INTERVIEW','DISCARDED') NOT NULL,
  `title` varchar(300) DEFAULT NULL,
  `company` varchar(200) DEFAULT NULL,
  `location` varchar(200) DEFAULT NULL,
  `salary` varchar(200) DEFAULT NULL,
  `applied` tinyint(1) DEFAULT '0',
  `discarded` tinyint(1) DEFAULT '0',
  `interview` tinyint(1) DEFAULT '0',
  `interview_rh` tinyint(1) DEFAULT '0',
  `interview_tech` tinyint(1) DEFAULT '0',
  `interview_technical_test` tinyint(1) DEFAULT '0',
  `web_page` varchar(100) DEFAULT NULL,
  `required_technologies` varchar(1000) DEFAULT NULL,
  `optional_technologies` varchar(1000) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_snapshot_reason` (`snapshot_reason`),
  KEY `idx_snapshot_at` (`snapshot_at`),
  KEY `idx_platform` (`platform`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;


/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `scrapper_state`
--
CREATE TABLE IF NOT EXISTS `scrapper_state` (
  `site` varchar(100) NOT NULL,
  `state` JSON NOT NULL,
  `created` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `modified` TIMESTAMP NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`site`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

--
-- Table structure for table `company_synonyms`
--
CREATE TABLE IF NOT EXISTS `company_synonyms` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(200) NOT NULL,
  `group_id` INT NOT NULL,
  `created` DATETIME DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_name` (`name`),
  KEY `group_id_idx` (`group_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

--
-- Migration: multi-value modality.
-- A job offer can allow several arrangements at once (e.g. "remote or hybrid"),
-- so modality is a SET instead of a single-value ENUM. Existing single values
-- remain valid, so no data backfill is needed.
--
ALTER TABLE jobs MODIFY COLUMN modality SET('REMOTE', 'HYBRID', 'ON_SITE') DEFAULT NULL;

--
-- Migration: hybrid arrangement details extracted by aiEnrich.
-- Free-text summary of the hybrid arrangement stated in the offer (e.g. "3 days
-- remote / 2 days office"); NULL when the offer is not hybrid or states no detail.
--
ALTER TABLE jobs ADD COLUMN hybrid_info VARCHAR(500) DEFAULT NULL;

--
-- Migration: index the pending AI-enrichment scan.
-- The aiEnrich watcher selects `id` for jobs that are not enriched yet, ordered by
-- created DESC. `created_index` alone only serves the ORDER BY, so with nothing
-- pending the query still walks every index entry (~8.2k rows, ~50 ms per cycle);
-- leading with ai_enriched restricts it to the two pending ranges (NULL and 0).
--
ALTER TABLE jobs ADD INDEX idx_jobs_pending_created (ai_enriched, created);

--
-- Migration: index the watcher recently-enriched safety-net scan.
-- The watcher polls for ai_enriched jobs whose modified timestamp is recent and
-- that still have no watcher_match row. idx_jobs_pending_created leads with
-- ai_enriched but orders by created, so the modified >= NOW()-interval filter
-- still scans the whole ai_enriched range; leading with (ai_enriched, modified)
-- makes that time window sargable.
--
ALTER TABLE jobs ADD INDEX idx_jobs_pending_modified (ai_enriched, modified);

--
-- Migration: index the snapshot date range used by the combined statistics.
-- Stats filter snapshots with original_created_at >= / <= (sargable) but the column
-- had no index, so the range was a full table scan of ~105k rows. platform is added
-- second so the per-source COUNT(*) reads the index instead of the rows.
--
ALTER TABLE job_snapshots ADD INDEX idx_snapshots_original_created_at (original_created_at, platform);


