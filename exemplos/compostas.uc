// Atribuição composta em todo tipo de alvo: variável, arranjo, registro e ponteiro.
{
  int x;
  int[3] a;
  record { int total; } r;
  int # p;

  x = 10;
  x += 5;   print(x);     // 15
  x -= 3;   print(x);     // 12
  x *= 2;   print(x);     // 24
  x /= 5;   print(x);     // 4

  a[2] = 7;
  a[2] += a[2] * 2;  print(a[2]);   // 21

  r.total = 1;
  r.total *= 42;     print(r.total); // 42

  p = &x;
  #p += 100;         print(x);       // 104
}
