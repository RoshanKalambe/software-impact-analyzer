from auth import login
from student import get_student

def main():
    login("admin", "1234")
    get_student(1)

if __name__ == "__main__":
    main()