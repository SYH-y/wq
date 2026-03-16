"""
简化版本：快速将图片导入AI知识库
直接运行此脚本即可
"""

from image_knowledge_base import ImageKnowledgeBase, DB_CONFIG

def main():
    # 初始化知识库
    kb = ImageKnowledgeBase(DB_CONFIG)
    kb.connect()
    kb.create_tables()
    
    print("\n" + "="*60)
    print("🖼️  图片AI知识库管理系统")
    print("="*60)
    
    while True:
        print("\n请选择操作:")
        print("1. 批量导入图片目录")
        print("2. 导入单个图片")
        print("3. 列出所有图片")
        print("4. 按标签搜索")
        print("5. 按描述搜索")
        print("6. 查看图片详情")
        print("7. 导出图片文件")
        print("8. 删除图片")
        print("9. 查看统计信息")
        print("0. 退出")
        
        choice = input("\n请输入选项 (0-9): ").strip()
        
        if choice == "1":
            # 批量导入
            dir_path = input("请输入目录路径: ").strip()
            tags = input("请输入标签（逗号分隔，留空跳过）: ").strip()
            recursive = input("是否递归子目录? (y/n，默认y): ").strip().lower() != "n"
            
            if os.path.exists(dir_path):
                kb.batch_insert_images(dir_path, tags=tags, recursive=recursive)
            else:
                print("❌ 目录不存在")
        
        elif choice == "2":
            # 单个图片
            file_path = input("请输入图片路径: ").strip()
            tags = input("请输入标签（逗号分隔）: ").strip()
            desc = input("请输入描述: ").strip()
            category = input("请输入分类: ").strip()
            
            if os.path.exists(file_path):
                kb.insert_image(file_path, tags=tags, description=desc, category=category)
            else:
                print("❌ 文件不存在")
        
        elif choice == "3":
            # 列出图片
            limit = input("显示数量 (默认20): ").strip()
            kb.list_all_images(limit=int(limit) if limit else 20)
        
        elif choice == "4":
            # 标签搜索
            keyword = input("请输入标签关键词: ").strip()
            limit = input("显示数量 (默认10): ").strip()
            kb.search_by_tags(keyword, limit=int(limit) if limit else 10)
        
        elif choice == "5":
            # 描述搜索
            keyword = input("请输入描述关键词: ").strip()
            limit = input("显示数量 (默认10): ").strip()
            kb.search_by_description(keyword, limit=int(limit) if limit else 10)
        
        elif choice == "6":
            # 查看详情
            img_id = input("请输入图片ID: ").strip()
            if img_id.isdigit():
                kb.get_image_info(int(img_id))
        
        elif choice == "7":
            # 导出图片
            img_id = input("请输入图片ID: ").strip()
            output = input("请输入保存路径: ").strip()
            if img_id.isdigit() and output:
                kb.get_image_by_id(int(img_id), output_path=output)
        
        elif choice == "8":
            # 删除图片
            img_id = input("请输入要删除的图片ID: ").strip()
            if img_id.isdigit():
                confirm = input("确认删除? (y/n): ").strip().lower()
                if confirm == "y":
                    kb.delete_image(int(img_id))
        
        elif choice == "9":
            # 统计信息
            kb.get_stats()
        
        elif choice == "0":
            print("\n👋 再见！")
            break
        
        else:
            print("❌ 无效选项")
    
    kb.close()


if __name__ == "__main__":
    import os
    main()
