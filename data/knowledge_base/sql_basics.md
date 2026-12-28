# 数据库与 SQL 基础

关系型数据库以“表”存储数据：每一行是一条记录，每一列是一个字段，通常用主键（Primary Key）唯一标识一行记录。

基本查询语句使用 SELECT 选择列、FROM 指定表、WHERE 过滤条件、ORDER BY 排序、LIMIT 限制返回条数。例如 `SELECT name FROM student WHERE score > 60`。

聚合函数 COUNT、SUM、AVG、MAX、MIN 用于统计，常与 GROUP BY 搭配按某个字段分组计算，HAVING 则用于对分组后的结果再做过滤。

连接（JOIN）用于关联多张表：INNER JOIN 只保留两表匹配的行（交集），LEFT JOIN 保留左表的全部行、右表无匹配时以空值填充。

索引（Index）用于加快查询速度，相当于为字段建立快速查找结构；但索引会增加写入和存储开销，因此一般建在高频查询的列上。

事务（Transaction）是一组要么全部成功、要么全部回滚的操作，具备原子性、一致性、隔离性和持久性，即 ACID 四大特性，用于保证数据一致。