def add_four_numbers(*args):
    """Accepts exactly four numbers as positional arguments and returns their sum."""
    if len(args) != 4:
        raise ValueError(f"Expected exactly 4 arguments, got {len(args)}")
    return sum(args)

def multiply_six_numbers(*args):
    """Accepts exactly six numbers as positional arguments and returns their product."""
    if len(args) != 6:
        raise ValueError(f"Expected exactly 6 arguments, got {len(args)}")
    product = 1
    for num in args:
        product *= num
    return product

if __name__ == "__main__":
    try:
        sum_result = add_four_numbers(10, 20, 30, 40)
        print(f"The sum is: {sum_result}")
    except ValueError as e:
        print(f"Error in add_four_numbers: {e}")

    try:
        prod_result = multiply_six_numbers(1, 2, 3, 4, 5, 6)
        print(f"The product is: {prod_result}")
    except ValueError as e:
        print(f"Error in multiply_six_numbers: {e}")
