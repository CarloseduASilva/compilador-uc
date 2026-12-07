// Menor divisor de n maior que 1: o break sai do for.
{
  int n;
  int d;

  read(n);
  for (d = 2; d <= n; d += 1) {
    if (n - (n / d) * d == 0)
      break;
  }
  print(d);
}
