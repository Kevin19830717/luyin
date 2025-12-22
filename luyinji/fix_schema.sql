-- 添加user_id字段到app01_recording表
ALTER TABLE app01_recording ADD COLUMN user_id INT;

-- 更新现有记录，设置默认用户ID为1（假设默认用户的ID是1）
UPDATE app01_recording SET user_id = 1 WHERE user_id IS NULL;

-- 设置user_id字段为非空
ALTER TABLE app01_recording MODIFY COLUMN user_id INT NOT NULL;

-- 添加外键约束
ALTER TABLE app01_recording ADD CONSTRAINT app01_recording_user_id_fk 
FOREIGN KEY (user_id) REFERENCES app01_user(id);