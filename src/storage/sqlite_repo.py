import sqlite3
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from ..models.domain import Task, Result, Product, TaskStatus, TaskType

class SQLiteRepository:
    """SQLite repository for storing tasks and results"""
    
    def __init__(self, db_path: str = "subaru_ai.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Tasks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    url TEXT,
                    commands TEXT,
                    parameters TEXT,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    error_message TEXT,
                    retry_count INTEGER DEFAULT 0,
                    max_retries INTEGER DEFAULT 3
                )
            """)
            
            # Results table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    success BOOLEAN NOT NULL,
                    data TEXT,
                    error_message TEXT,
                    execution_time REAL,
                    screenshot_path TEXT,
                    metadata TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                )
            """)
            
            # Products table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    result_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    price TEXT,
                    description TEXT,
                    image_url TEXT,
                    availability TEXT,
                    specifications TEXT,
                    reviews TEXT,
                    metadata TEXT,
                    FOREIGN KEY (result_id) REFERENCES results (id)
                )
            """)
            
            conn.commit()
    
    def save_task(self, task: Task) -> bool:
        """Save task to database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO tasks 
                    (id, type, description, url, commands, parameters, status, 
                     created_at, updated_at, started_at, completed_at, error_message, 
                     retry_count, max_retries)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    task.id,
                    task.type.value,
                    task.description,
                    task.url,
                    json.dumps(task.commands),
                    json.dumps(task.parameters),
                    task.status.value,
                    task.created_at.isoformat(),
                    task.updated_at.isoformat(),
                    task.started_at.isoformat() if task.started_at else None,
                    task.completed_at.isoformat() if task.completed_at else None,
                    task.error_message,
                    task.retry_count,
                    task.max_retries
                ))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error saving task: {e}")
            return False
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get task by ID"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
                row = cursor.fetchone()
                
                if row:
                    return self._row_to_task(row)
                return None
        except Exception as e:
            print(f"Error getting task: {e}")
            return None
    
    def get_tasks_by_status(self, status: TaskStatus) -> List[Task]:
        """Get tasks by status"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC", (status.value,))
                rows = cursor.fetchall()
                return [self._row_to_task(row) for row in rows]
        except Exception as e:
            print(f"Error getting tasks by status: {e}")
            return []
    
    def save_result(self, result: Result) -> int:
        """Save result to database and return result ID"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO results 
                    (task_id, success, data, error_message, execution_time, 
                     screenshot_path, metadata, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    result.task_id,
                    result.success,
                    json.dumps(result.data),
                    result.error_message,
                    result.execution_time,
                    result.screenshot_path,
                    json.dumps(result.metadata),
                    result.created_at.isoformat()
                ))
                
                result_id = cursor.lastrowid
                
                # Save products
                for product in result.extracted_products:
                    cursor.execute("""
                        INSERT INTO products 
                        (result_id, name, price, description, image_url, availability, 
                         specifications, reviews, metadata)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        result_id,
                        product.name,
                        product.price,
                        product.description,
                        product.image_url,
                        product.availability,
                        json.dumps(product.specifications),
                        json.dumps(product.reviews),
                        json.dumps(product.metadata)
                    ))
                
                conn.commit()
                return result_id
        except Exception as e:
            print(f"Error saving result: {e}")
            return -1
    
    def get_result(self, result_id: int) -> Optional[Result]:
        """Get result by ID"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM results WHERE id = ?", (result_id,))
                row = cursor.fetchone()
                
                if row:
                    result = self._row_to_result(row)
                    
                    # Get products for this result
                    cursor.execute("SELECT * FROM products WHERE result_id = ?", (result_id,))
                    product_rows = cursor.fetchall()
                    result.extracted_products = [self._row_to_product(row) for row in product_rows]
                    
                    return result
                return None
        except Exception as e:
            print(f"Error getting result: {e}")
            return None
    
    def _row_to_task(self, row) -> Task:
        """Convert database row to Task object"""
        return Task(
            id=row[0],
            type=TaskType(row[1]),
            description=row[2],
            url=row[3],
            commands=json.loads(row[4]) if row[4] else [],
            parameters=json.loads(row[5]) if row[5] else {},
            status=TaskStatus(row[6]),
            created_at=datetime.fromisoformat(row[7]),
            updated_at=datetime.fromisoformat(row[8]),
            started_at=datetime.fromisoformat(row[9]) if row[9] else None,
            completed_at=datetime.fromisoformat(row[10]) if row[10] else None,
            error_message=row[11],
            retry_count=row[12],
            max_retries=row[13]
        )
    
    def _row_to_result(self, row) -> Result:
        """Convert database row to Result object"""
        return Result(
            task_id=row[1],
            success=bool(row[2]),
            data=json.loads(row[3]) if row[3] else {},
            error_message=row[4],
            execution_time=row[5],
            screenshot_path=row[6],
            metadata=json.loads(row[7]) if row[7] else {},
            created_at=datetime.fromisoformat(row[8])
        )
    
    def _row_to_product(self, row) -> Product:
        """Convert database row to Product object"""
        return Product(
            name=row[2],
            price=row[3],
            description=row[4],
            image_url=row[5],
            availability=row[6],
            specifications=json.loads(row[7]) if row[7] else {},
            reviews=json.loads(row[8]) if row[8] else [],
            metadata=json.loads(row[9]) if row[9] else {}
        )
