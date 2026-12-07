// Erro semântico: a condição do for precisa ser booleana.
{
  int i;
  for (i = 10; i; i -= 1)
    print(i);
}
